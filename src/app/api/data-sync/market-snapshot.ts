import { neon } from "@neondatabase/serverless";

function marketConnection() {
  const url = process.env.MARKET_DATABASE_URL ?? process.env.DATABASE_URL;
  if (!url) return null;
  const schema = process.env.MARKET_DB_SCHEMA?.trim() || "market_data";
  if (!/^[a-zA-Z_][a-zA-Z0-9_]*$/.test(schema)) throw new Error("Invalid market schema");
  const sql = neon(url, { fetchOptions: { cache: "no-store", signal: AbortSignal.timeout(10_000) } });
  return { sql, schema };
}

// Mirror FastAPI's load_latest_snapshot in a single read so metadata and
// normalized statement rows come from the same database transaction.
export async function readMarketSnapshot() {
  const connection = marketConnection();
  if (!connection) return null;
  const { sql, schema } = connection;
  const [row] = await sql.query(`
    WITH latest AS (
      SELECT payload FROM "${schema}".market_snapshots
      ORDER BY fetched_at DESC, id DESC LIMIT 1
    ), periods AS (
      SELECT DISTINCT ON (ticker) id, ticker, period, report_date, record_count
      FROM "${schema}".financial_statement_periods
      ORDER BY ticker, period DESC
    ), statements AS (
      SELECT p.ticker, json_build_object(
        'period', p.period, 'reportDate', p.report_date, 'recordCount', p.record_count,
        'items', COALESCE(json_agg(json_build_object(
          'code', NULLIF(i.item_code, ''), 'label', i.label, 'value', i.value, 'unit', i.unit
        ) ORDER BY i.position) FILTER (WHERE i.id IS NOT NULL), '[]'::json)
      ) AS statement
      FROM periods p LEFT JOIN "${schema}".financial_statement_items i ON i.period_id = p.id
      GROUP BY p.id, p.ticker, p.period, p.report_date, p.record_count
    )
    SELECT payload, (SELECT json_object_agg(ticker, statement) FROM statements) AS fundamentals
    FROM latest
  `);
  if (!row?.payload?.fetchedAt || !row.payload.prices) return null;
  return { ...row.payload, fundamentals: row.fundamentals ?? {}, status: "ready", storage: "database", source: "direct_db" };
}

export async function readDailyPrices(symbols: string[], start: string, end: string) {
  const connection = marketConnection();
  if (!connection) return null;
  const { sql, schema } = connection;
  const [result] = await sql.query(`
    WITH daily AS (
      SELECT trade_date AS date, json_object_agg(ticker, close) AS prices
      FROM "${schema}".market_prices_daily
      WHERE ticker = ANY($1::text[]) AND trade_date BETWEEN $2::date AND $3::date
      GROUP BY trade_date
    )
    SELECT payload, (SELECT json_agg(daily ORDER BY date) FROM daily) AS rows
    FROM "${schema}".market_snapshots ORDER BY fetched_at DESC, id DESC LIMIT 1
  `, [symbols, start, end]);
  return result?.rows?.length ? result : null;
}
