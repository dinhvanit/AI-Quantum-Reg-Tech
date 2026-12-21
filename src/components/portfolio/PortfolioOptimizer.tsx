"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Atom, BrainCircuit, LoaderCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Slider } from "@/components/ui/slider";
import { formatNumber, formatPct } from "@/lib/format";
import { apiErrorDetail } from "@/lib/api-error";

type OptimizerMetrics = {
  expectedReturn: number;
  esgScore: number;
  rFinTotal: number;
  annualizedVolatility: number;
};
type OptimizerMethod = "markowitz" | "qubo";
type QuboSolver = "auto" | "exact" | "sa" | "qaoa";
type QuboSolverUsed = "exact" | "sa" | "qaoa";
type QuboQaoaStats = {
  mixer: string;
  layers: number;
  restarts: number;
  maxiter: number;
  shots: number;
  probabilityOptimal: number;
  probabilityFeasible: number;
  uniformProbabilityOptimal: number;
  uniformProbabilityFeasible: number;
  conditionalOptimalProbability: number;
  conditionalExpectedEnergy: number;
  approximationRatio: number;
  parameters: number[];
  sampleFeasible: boolean;
};
type QuboDetails = {
  cardinality: number;
  candidateLimit: number;
  candidateTickers: string[];
  selectedTickers: string[];
  solverRequested: QuboSolver;
  solverUsed: QuboSolverUsed;
  penalty: number;
  energy: number;
  optimalEnergy: number | null;
  optimalTickers: string[] | null;
  optimalCount: number | null;
  matchesOptimal: boolean | null;
  approximationRatio: number | null;
  elapsedMs: number | null;
  seed: number;
  matrix: number[][];
  qaoa: QuboQaoaStats | null;
  sa: { steps: number; restarts: number } | null;
  caveats: string[];
};
type OptimizerPayload = {
  status: "prototype";
  method?: OptimizerMethod;
  qubo?: QuboDetails | null;
  dataYear: number;
  esgDataYear: number;
  riskFreeRate: number;
  tickers: string[];
  gamma: number;
  delta: number;
  riskAversionLambda: number;
  observations: { ticker: string; observations: number }[];
  weights: Record<string, number>;
  classicalWeights?: Record<string, number>;
  baselineWeights: Record<string, number>;
  metrics: OptimizerMetrics;
  classicalMetrics?: OptimizerMetrics;
  baselineMetrics: OptimizerMetrics;
  warnings?: string[];
};

const money = (amount: number) => new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(amount);
const SOLVER_LABELS: Record<QuboSolverUsed | QuboSolver, string> = {
  auto: "Tự động",
  exact: "Vét cạn",
  sa: "Simulated Annealing",
  qaoa: "QAOA (mô phỏng)",
};
const CANDIDATE_LIMIT = 12;

export function PortfolioOptimizer({ dataYear, tickers, capital, acceptedOsintLevels, onApply }: {
  dataYear: number;
  tickers: string[];
  capital: number;
  acceptedOsintLevels: Record<string, number>;
  onApply: (weights: Record<string, number>, method: OptimizerMethod) => void;
}) {
  const [gammaStep, setGammaStep] = useState(30);
  const [deltaStep, setDeltaStep] = useState(25);
  const [method, setMethod] = useState<OptimizerMethod>("markowitz");
  const [quboSolver, setQuboSolver] = useState<QuboSolver>("auto");
  const [quboK, setQuboK] = useState(5);
  const [result, setResult] = useState<(OptimizerPayload & { signature: string }) | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const requestedSignature = useRef("");
  const gamma = gammaStep / 100;
  const delta = deltaStep / 100;
  const accepted = useMemo(
    () => Object.fromEntries(tickers.map((ticker) => [ticker, acceptedOsintLevels[ticker] ?? 0])),
    [tickers, acceptedOsintLevels],
  );
  const maxK = Math.max(3, Math.min(CANDIDATE_LIMIT, tickers.length));
  const effectiveK = Math.min(Math.max(3, quboK), maxK);
  const signature = useMemo(() => JSON.stringify({
    dataYear, tickers: [...tickers].sort(), gamma, delta, accepted,
    method, ...(method === "qubo" ? { quboK: effectiveK, quboSolver } : {}),
  }), [dataYear, tickers, gamma, delta, accepted, method, effectiveK, quboSolver]);
  const currentResult = result?.signature === signature ? result : null;

  const calculate = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/portfolio/optimize", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          data_year: dataYear,
          tickers,
          gamma,
          delta,
          accepted_osint_levels: accepted,
          method,
          ...(method === "qubo" ? { qubo: { cardinality: effectiveK, solver: quboSolver, candidate_limit: CANDIDATE_LIMIT } } : {}),
        }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(apiErrorDetail(payload.detail, "Không tính được phương án tối ưu."));
      setResult({ ...payload, signature });
      onApply(payload.weights, payload.method ?? method);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không tính được phương án tối ưu.");
    } finally {
      setLoading(false);
    }
  }, [accepted, dataYear, delta, effectiveK, gamma, method, onApply, quboSolver, signature, tickers]);

  useEffect(() => {
    if (tickers.length >= 3 && requestedSignature.current !== signature) {
      // Gộp thay đổi liên tiếp của slider γ/δ/K và lựa chọn bộ giải thành một request.
      const timer = window.setTimeout(() => {
        requestedSignature.current = signature;
        void calculate();
      }, 300);
      return () => window.clearTimeout(timer);
    }
  }, [calculate, signature, tickers.length]);

  return (
    <Card className="border-primary/20">
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="flex flex-wrap items-center gap-2">
              <BrainCircuit className="size-5 text-primary" />Tối ưu danh mục
              {method === "qubo" && <Badge variant="outline" className="border-quantum/40 bg-quantum/10 text-quantum">QUBO · Mô phỏng / Vòng 2</Badge>}
            </CardTitle>
            <CardDescription>
              Hệ thống tự tính và áp dụng tỷ trọng vào biểu đồ tăng trưởng. Điều chỉnh γ/δ hoặc bấm “Cập nhật đề xuất” để tính lại.
              Chế độ QUBO chọn đúng K mã với tỷ trọng đều 1/K và giải bằng mô phỏng trên CPU.
            </CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Phương pháp tối ưu">
          <Button
            size="sm"
            variant={method === "markowitz" ? "default" : "outline"}
            onClick={() => setMethod("markowitz")}
            aria-pressed={method === "markowitz"}
          >
            Markowitz + ESG
          </Button>
          <Button
            size="sm"
            variant={method === "qubo" ? "default" : "outline"}
            className={method === "qubo" ? "bg-quantum text-quantum-foreground hover:bg-quantum/90" : "border-quantum/40 text-quantum"}
            onClick={() => setMethod("qubo")}
            aria-pressed={method === "qubo"}
          >
            <Atom className="size-3.5" />QUBO / QAOA
          </Button>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          <CoefficientSlider label="γ · mức ưu tiên ESG" value={gammaStep} onChange={setGammaStep} />
          <CoefficientSlider label="δ · mức phạt RFin" value={deltaStep} onChange={setDeltaStep} />
        </div>

        {method === "qubo" && (
          <div className="space-y-4 rounded-lg border border-quantum/30 bg-quantum/[0.04] p-4">
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-3">
                  <Label className="text-sm">K · số mã được chọn</Label>
                  <span className="font-mono text-sm tabular-nums">{effectiveK} mã · mỗi mã {formatPct(1 / effectiveK, 1)}</span>
                </div>
                <Slider
                  value={[effectiveK]}
                  min={3}
                  max={maxK}
                  step={1}
                  disabled={tickers.length < 3 || maxK <= 3}
                  getAriaLabel={() => "Số mã K được chọn bằng QUBO"}
                  onValueChange={(next) => setQuboK(Array.isArray(next) ? next[0] : next)}
                />
                <p className="text-[11px] text-muted-foreground">Tỷ trọng đều 1/K ≤ 40% khi K ≥ 3. Ứng viên: {Math.min(CANDIDATE_LIMIT, tickers.length)}/{tickers.length} mã có điểm aᵢ cao nhất.</p>
              </div>
              <div className="space-y-2">
                <Label htmlFor="qubo-solver" className="text-sm">Bộ giải QUBO</Label>
                <select
                  id="qubo-solver"
                  value={quboSolver}
                  onChange={(event) => setQuboSolver(event.target.value as QuboSolver)}
                  className="h-8 w-full rounded-md border bg-background px-2 text-xs"
                >
                  <option value="auto">Tự động (vét cạn ≤ 4 mã, QAOA ≤ 12 mã, còn lại SA)</option>
                  <option value="qaoa">QAOA — mô phỏng vector trạng thái</option>
                  <option value="sa">Simulated Annealing</option>
                  <option value="exact">Vét cạn (chuẩn so sánh)</option>
                </select>
                <p className="text-[11px] text-muted-foreground">QAOA dùng mixer XY giữ đúng K mã; không chạy trên phần cứng lượng tử thật.</p>
              </div>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={calculate} disabled={loading || tickers.length < 3}>
            {loading ? <LoaderCircle className="animate-spin" /> : null}{loading ? "Đang tối ưu" : "Cập nhật đề xuất"}
          </Button>
        </div>
        {error && <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-xs text-destructive">{error}</p>}
        {loading && !currentResult && <p role="status" className="text-sm text-muted-foreground">Tính tỷ trọng phù hợp với danh mục đã chọn…</p>}

        {currentResult && <div className="space-y-4 border-t pt-4">
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <Metric label="Lợi suất kỳ vọng" value={currentResult.metrics.expectedReturn} percent />
            <Metric label="Biến động năm hóa" value={currentResult.metrics.annualizedVolatility} percent />
            <Metric label="Điểm ESG" value={currentResult.metrics.esgScore} />
            <Metric label="Rủi ro tài chính" value={currentResult.metrics.rFinTotal} />
          </div>
          {currentResult.qubo && <QuboResult qubo={currentResult.qubo} />}
          <p className="text-xs text-muted-foreground">Đầu vào: tài chính {currentResult.dataYear} · ESG {currentResult.esgDataYear} · Rf {formatPct(currentResult.riskFreeRate, 2)}{currentResult.dataYear === 2025 ? " (lãi suất trúng thầu TPCP 10 năm)" : " theo workbook"}.</p>
          <div className="overflow-x-auto rounded-lg border">
            <table className="w-full min-w-[360px] text-left text-xs">
              <thead><tr className="border-b bg-muted/30 text-muted-foreground"><th className="p-2">Mã</th><th className="p-2">{currentResult.method === "qubo" ? "Tỷ trọng QUBO" : "Tỷ trọng đề xuất"}</th><th className="p-2">Vốn đề xuất</th></tr></thead>
              <tbody>{resultTickers(currentResult).map((ticker) => <tr key={ticker} className="border-b last:border-0">
                <td className="p-2 font-semibold">{ticker}</td>
                <td className="p-2 font-mono">{formatPct(currentResult.weights[ticker], 2)}</td>
                <td className="p-2 font-mono">{money(capital * currentResult.weights[ticker])} ₫</td>
              </tr>)}</tbody>
            </table>
          </div>
          {currentResult.method === "qubo" && currentResult.qubo && (
            <p className="text-[11px] text-muted-foreground">
              Đã chọn {currentResult.qubo.selectedTickers.length}/{currentResult.qubo.candidateTickers.length} mã ứng viên; các mã còn lại có tỷ trọng 0%. Bước lọc ứng viên và tính hệ số QUBO dùng dữ liệu point-in-time của kỳ {currentResult.dataYear}.
            </p>
          )}
        </div>}
      </CardContent>
    </Card>
  );
}

function resultTickers(result: OptimizerPayload): string[] {
  if (result.method === "qubo") {
    return [...result.tickers]
      .filter((ticker) => (result.weights[ticker] ?? 0) > 1e-9)
      .sort((a, b) => (result.weights[b] ?? 0) - (result.weights[a] ?? 0));
  }
  return result.tickers;
}

function QuboResult({ qubo }: { qubo: QuboDetails }) {
  const qaoa = qubo.qaoa;
  return (
    <div className="space-y-3 rounded-lg border border-quantum/30 bg-quantum/[0.04] p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="outline" className="border-quantum/40 bg-quantum/10 text-quantum">
          QUBO · {SOLVER_LABELS[qubo.solverUsed]}
        </Badge>
        <span className="text-xs text-muted-foreground">
          Chọn {qubo.cardinality}/{qubo.candidateTickers.length} mã ứng viên · mỗi mã {formatPct(1 / qubo.cardinality, 2)} · {qubo.elapsedMs !== null ? `${Math.round(qubo.elapsedMs)} ms` : "—"}
        </span>
      </div>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <MiniStat label="Năng lượng E(x)" value={formatNumber(qubo.energy, 4)} />
        <MiniStat label="Năng lượng tối ưu (vét cạn)" value={qubo.optimalEnergy === null ? "—" : formatNumber(qubo.optimalEnergy, 4)} />
        <MiniStat label="Đúng nghiệm tối ưu" value={qubo.matchesOptimal === null ? "—" : qubo.matchesOptimal ? "Có" : "Chưa"} />
        <MiniStat label="Tỷ lệ xấp xỉ" value={qubo.approximationRatio === null ? "—" : formatNumber(qubo.approximationRatio, 3)} />
      </div>
      {qaoa && (
        <p className="text-xs text-muted-foreground">
          QAOA mô phỏng ({qaoa.mixer === "xy" ? "mixer XY giữ đúng K mã" : "mixer X chuẩn"}) · {qaoa.layers} lớp · P(tối ưu) {formatPct(qaoa.probabilityOptimal, 2)} (ngẫu nhiên {formatPct(qaoa.uniformProbabilityOptimal, 3)}) · P(đủ K mã) {formatPct(qaoa.probabilityFeasible, 1)} · {qaoa.shots} mẫu.
        </p>
      )}
      {qubo.sa && (
        <p className="text-xs text-muted-foreground">
          Simulated Annealing: {qubo.sa.steps.toLocaleString("vi-VN")} bước × {qubo.sa.restarts} lần khởi động lại · seed {qubo.seed}.
        </p>
      )}
      <ul className="space-y-1 text-[11px] text-muted-foreground">
        {qubo.caveats.map((caveat) => <li key={caveat}>· {caveat}</li>)}
      </ul>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-md border bg-background/70 p-2">
    <p className="text-[11px] text-muted-foreground">{label}</p>
    <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums">{value}</p>
  </div>;
}

function CoefficientSlider({ label, value, onChange }: { label: string; value: number; onChange: (value: number) => void }) {
  return <div className="space-y-2">
    <div className="flex items-center justify-between gap-3"><Label className="text-sm">{label}</Label><span className="font-mono text-sm tabular-nums">{(value / 100).toFixed(2)}</span></div>
    <Slider value={[value]} min={0} max={100} step={5} getAriaLabel={() => label} onValueChange={(next) => onChange(Array.isArray(next) ? next[0] : next)} />
  </div>;
}

function Metric({ label, value, percent = false }: { label: string; value: number; percent?: boolean }) {
  const format = percent ? formatPct(value, 2) : formatNumber(value, 3);
  return <div className="rounded-lg border p-2.5">
    <p className="text-[11px] text-muted-foreground">{label}</p>
    <p className="mt-1 font-mono text-sm font-semibold tabular-nums">{format}</p>
  </div>;
}
