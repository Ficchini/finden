"use client";

import { FormEvent, useEffect, useState } from "react";
import {
  ApiError,
  CORPORATE_CATEGORIES,
  api,
  formatCurrencyBRL,
  parseBrlToCents,
  type EventProject,
  type ProjectMatches,
} from "@/lib/api";

const SUGGESTED_PRIORITIES = [
  "telao-led",
  "som-corporativo",
  "gastronomia-premium",
  "sem-alcool",
  "estacionamento",
  "coffee-break",
];

export default function BriefingPage() {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [projects, setProjects] = useState<EventProject[]>([]);
  const [matchesData, setMatchesData] = useState<ProjectMatches | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Etapa 1 — Contexto
  const [title, setTitle] = useState("");
  const [eventType, setEventType] = useState("Convenção Corporativa");
  const [city, setCity] = useState("Indaiatuba");
  const [state, setState] = useState("SP");
  const [eventDate, setEventDate] = useState("");
  const [guestCount, setGuestCount] = useState(120);

  // Etapa 2 — Categorias, orçamento e prioridades
  const [selectedCategories, setSelectedCategories] = useState<string[]>([
    "espaco",
    "gastronomia",
    "audiovisual",
  ]);
  const [budgetBrl, setBudgetBrl] = useState("45000,00");
  const [selectedPriorities, setSelectedPriorities] = useState<string[]>([
    "telao-led",
    "estacionamento",
  ]);

  useEffect(() => {
    api
      .listProjects()
      .then(setProjects)
      .catch(() => {
        // Visitante não autenticado verá aviso ao submeter.
      });
  }, []);

  function toggleCategory(slug: string) {
    setSelectedCategories((prev) =>
      prev.includes(slug) ? prev.filter((c) => c !== slug) : [...prev, slug]
    );
  }

  function togglePriority(tag: string) {
    setSelectedPriorities((prev) =>
      prev.includes(tag) ? prev.filter((p) => p !== tag) : [...prev, tag]
    );
  }

  async function openProjectMatches(projectId: number) {
    setError(null);
    setSubmitting(true);
    try {
      const result = await api.getProjectMatches(projectId);
      setMatchesData(result);
      setStep(3);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Erro ao carregar matches.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitBriefing(e: FormEvent) {
    e.preventDefault();
    setError(null);

    const budgetCents = parseBrlToCents(budgetBrl);
    if (budgetCents === null) {
      setError("Informe um orçamento total válido em R$.");
      return;
    }
    if (selectedCategories.length === 0) {
      setError("Selecione ao menos 1 categoria para o evento.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await api.createProject({
        title,
        event_type: eventType,
        city,
        state,
        event_date: eventDate || null,
        guest_count: Number(guestCount),
        total_budget_cents: budgetCents,
        category_slugs: selectedCategories,
        priorities: selectedPriorities,
      });
      setProjects((prev) => [created, ...prev]);
      const result = await api.getProjectMatches(created.id);
      setMatchesData(result);
      setStep(3);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Faça login como contratante para gerar seu briefing."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="stack">
      <div>
        <h1 style={{ margin: "0 0 4px" }}>Briefing Corporativo &amp; Matching</h1>
        <p className="muted" style={{ margin: 0 }}>
          Etapa {step} de 3 · Ranking 100% determinístico e explicável.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {step === 1 && (
        <section className="card stack">
          <h2 style={{ margin: 0, fontSize: 18 }}>1. Dados do Evento</h2>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="title">Nome do projeto/evento</label>
              <input
                id="title"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Ex.: Convenção Comercial Q4"
              />
            </div>
            <div className="field">
              <label htmlFor="etype">Tipo de evento</label>
              <select
                id="etype"
                value={eventType}
                onChange={(e) => setEventType(e.target.value)}
              >
                <option>Convenção Corporativa</option>
                <option>Treinamento / Workshop</option>
                <option>Lançamento de Produto</option>
                <option>Confraternização de Empresa</option>
              </select>
            </div>
          </div>

          <div className="grid-3">
            <div className="field">
              <label htmlFor="bcity">Cidade</label>
              <input
                id="bcity"
                required
                value={city}
                onChange={(e) => setCity(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="bstate">UF</label>
              <input
                id="bstate"
                required
                maxLength={2}
                value={state}
                onChange={(e) => setState(e.target.value.toUpperCase())}
              />
            </div>
            <div className="field">
              <label htmlFor="guests">Convidados (20–300 ideal)</label>
              <input
                id="guests"
                type="number"
                min={1}
                required
                value={guestCount}
                onChange={(e) => setGuestCount(Number(e.target.value))}
              />
            </div>
          </div>

          <div className="field" style={{ maxWidth: 260 }}>
            <label htmlFor="edate">Data prevista (opcional)</label>
            <input
              id="edate"
              type="date"
              value={eventDate}
              onChange={(e) => setEventDate(e.target.value)}
            />
          </div>

          <div>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                if (title.trim().length < 3) {
                  setError("Informe um título com pelo menos 3 caracteres.");
                  return;
                }
                setError(null);
                setStep(2);
              }}
            >
              Continuar para Categorias e Orçamento
            </button>
          </div>
        </section>
      )}

      {step === 2 && (
        <form className="card stack" onSubmit={handleSubmitBriefing}>
          <h2 style={{ margin: 0, fontSize: 18 }}>2. Categorias, Orçamento &amp; Prioridades</h2>

          <div className="field">
            <label>Categorias necessárias</label>
            <div className="chip-grid">
              {CORPORATE_CATEGORIES.map((c) => (
                <button
                  key={c.slug}
                  type="button"
                  className={`chip ${selectedCategories.includes(c.slug) ? "chip-active" : ""}`}
                  onClick={() => toggleCategory(c.slug)}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          <div className="field" style={{ maxWidth: 300 }}>
            <label htmlFor="budget">Orçamento total estimado (R$)</label>
            <input
              id="budget"
              required
              value={budgetBrl}
              onChange={(e) => setBudgetBrl(e.target.value)}
              placeholder="45000,00"
            />
          </div>

          <div className="field">
            <label>Prioridades do evento</label>
            <div className="chip-grid">
              {SUGGESTED_PRIORITIES.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  className={`chip ${selectedPriorities.includes(tag) ? "chip-active" : ""}`}
                  onClick={() => togglePriority(tag)}
                >
                  {tag}
                </button>
              ))}
            </div>
          </div>

          <div className="row">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setStep(1)}
            >
              Voltar
            </button>
            <button type="submit" className="btn btn-accent" disabled={submitting}>
              {submitting ? "Calculando compatibilidade..." : "Ver Fornecedores Compatíveis"}
            </button>
          </div>
        </form>
      )}

      {step === 3 && matchesData && (
        <section className="stack">
          <div className="card row" style={{ justifyContent: "space-between" }}>
            <div>
              <h2 style={{ margin: "0 0 4px", fontSize: 20 }}>{matchesData.project.title}</h2>
              <p className="muted" style={{ margin: 0 }}>
                {matchesData.project.city}/{matchesData.project.state} ·{" "}
                {matchesData.project.guest_count} convidados · Orçamento:{" "}
                {formatCurrencyBRL(matchesData.project.total_budget_cents)}
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setStep(1)}
            >
              Novo Briefing
            </button>
          </div>

          {Object.entries(matchesData.matches_by_category).map(([slug, items]) => (
            <div key={slug} className="stack">
              <h3 style={{ margin: "8px 0 0", textTransform: "capitalize" }}>
                Categoria: {slug} ({items.length})
              </h3>
              {items.length === 0 ? (
                <div className="card muted">
                  Nenhum fornecedor aprovado nesta categoria ainda.
                </div>
              ) : (
                <div className="grid-2">
                  {items.map((item) => (
                    <article key={item.vendor_id} className="card stack">
                      <div className="row" style={{ justifyContent: "space-between" }}>
                        <strong>{item.company_name}</strong>
                        <span
                          className={`badge ${
                            item.score >= 75
                              ? "badge-ok"
                              : item.score >= 50
                                ? "badge-warn"
                                : "badge-danger"
                          }`}
                        >
                          {item.score}% compatível
                        </span>
                      </div>

                      {item.match_reasons.length > 0 && (
                        <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
                          {item.match_reasons.map((r) => (
                            <li key={r}>{r}</li>
                          ))}
                        </ul>
                      )}

                      {item.mismatch_warnings.length > 0 && (
                        <div className="alert alert-warn" style={{ fontSize: 13 }}>
                          {item.mismatch_warnings.join(" · ")}
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </div>
          ))}
        </section>
      )}

      {projects.length > 0 && (
        <section className="card stack">
          <h2 style={{ margin: 0, fontSize: 16 }}>Meus projetos anteriores</h2>
          <div className="stack">
            {projects.map((p) => (
              <div
                key={p.id}
                className="row"
                style={{
                  justifyContent: "space-between",
                  borderTop: "1px solid var(--border)",
                  paddingTop: 10,
                }}
              >
                <div>
                  <strong>{p.title}</strong>
                  <div className="muted">
                    {p.city}/{p.state} · {p.guest_count} convidados ·{" "}
                    {formatCurrencyBRL(p.total_budget_cents)}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => openProjectMatches(p.id)}
                >
                  Ver Matches
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
