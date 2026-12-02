"use client";

import { useEffect, useState } from "react";
import { ApiError, api, type VendorProfile } from "@/lib/api";

type FilterStatus = "pending" | "approved" | "rejected";

export default function AdminApprovalPage() {
  const [statusFilter, setStatusFilter] = useState<FilterStatus>("pending");
  const [vendors, setVendors] = useState<VendorProfile[]>([]);
  const [reasons, setReasons] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function loadQueue(targetStatus: FilterStatus) {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listAdminVendors(targetStatus);
      setVendors(list);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Não foi possível carregar a fila de fornecedores."
      );
      setVendors([]);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadQueue(statusFilter);
  }, [statusFilter]);

  async function handleApprove(vendorId: number) {
    setError(null);
    setNotice(null);
    try {
      await api.decideApproval(vendorId, { status: "approved" });
      setNotice("Fornecedor aprovado e já elegível no matching.");
      await loadQueue(statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao aprovar.");
    }
  }

  async function handleReject(vendorId: number) {
    const reason = (reasons[vendorId] ?? "").trim();
    if (!reason) {
      setError("Informe o motivo da reprovação antes de confirmar.");
      return;
    }
    setError(null);
    setNotice(null);
    try {
      await api.decideApproval(vendorId, {
        status: "rejected",
        rejection_reason: reason,
      });
      setNotice("Fornecedor reprovado com motivo registrado em status_audit_logs.");
      await loadQueue(statusFilter);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao reprovar.");
    }
  }

  return (
    <div className="stack">
      <div>
        <h1 style={{ margin: "0 0 4px" }}>Curadoria de Fornecedores (Admin)</h1>
        <p className="muted" style={{ margin: 0 }}>
          Tela única de moderação da V1: toda decisão é gravada em auditoria.
        </p>
      </div>

      <div className="row">
        {(["pending", "approved", "rejected"] as const).map((st) => (
          <button
            key={st}
            type="button"
            className={`btn ${statusFilter === st ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setStatusFilter(st)}
          >
            {st === "pending"
              ? "Pendentes"
              : st === "approved"
                ? "Aprovados"
                : "Reprovados"}
          </button>
        ))}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-ok">{notice}</div>}

      {loading ? (
        <p className="muted">Carregando fila...</p>
      ) : vendors.length === 0 ? (
        <div className="card muted">Nenhum fornecedor nesta fila.</div>
      ) : (
        <div className="stack">
          {vendors.map((v) => (
            <article key={v.id} className="card stack">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <div>
                  <h2 style={{ margin: "0 0 4px", fontSize: 18 }}>{v.company_name}</h2>
                  <p className="muted" style={{ margin: 0 }}>
                    {v.city}/{v.state} · Capacidade: {v.min_guests}–{v.max_guests} convidados
                  </p>
                </div>
                <span
                  className={`badge ${
                    v.approval_status === "approved"
                      ? "badge-ok"
                      : v.approval_status === "rejected"
                        ? "badge-danger"
                        : "badge-warn"
                  }`}
                >
                  {v.approval_status}
                </span>
              </div>

              {v.description && <p style={{ margin: 0 }}>{v.description}</p>}

              {v.tags.length > 0 && (
                <div className="chip-grid">
                  {v.tags.map((t) => (
                    <span key={t} className="badge badge-ok">
                      {t}
                    </span>
                  ))}
                </div>
              )}

              {v.rejection_reason && (
                <div className="alert alert-warn">
                  <strong>Último motivo:</strong> {v.rejection_reason}
                </div>
              )}

              <div className="grid-2" style={{ alignItems: "end" }}>
                <div className="field">
                  <label htmlFor={`reason-${v.id}`}>
                    Motivo (obrigatório para reprovar)
                  </label>
                  <input
                    id={`reason-${v.id}`}
                    value={reasons[v.id] ?? ""}
                    onChange={(e) =>
                      setReasons((prev) => ({ ...prev, [v.id]: e.target.value }))
                    }
                    placeholder="Ex.: Faltam fotos reais ou descrição incompleta"
                  />
                </div>
                <div className="row">
                  <button
                    type="button"
                    className="btn btn-accent"
                    onClick={() => handleApprove(v.id)}
                  >
                    Aprovar
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => handleReject(v.id)}
                  >
                    Reprovar
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
