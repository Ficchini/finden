"use client";

import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import {
  ApiError,
  CORPORATE_CATEGORIES,
  api,
  formatCurrencyBRL,
  parseBrlToCents,
  type VendorShowcase,
} from "@/lib/api";

export default function VendorDashboardPage() {
  const [showcase, setShowcase] = useState<VendorShowcase | null>(null);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  // Perfil comercial
  const [companyName, setCompanyName] = useState("");
  const [description, setDescription] = useState("");
  const [city, setCity] = useState("Indaiatuba");
  const [state, setState] = useState("SP");
  const [serviceCities, setServiceCities] = useState("Campinas, Salto, Itu");
  const [tags, setTags] = useState("estacionamento, telao-led");
  const [minGuests, setMinGuests] = useState(20);
  const [maxGuests, setMaxGuests] = useState(250);

  // Novo serviço
  const [categorySlug, setCategorySlug] = useState("espaco");
  const [serviceTitle, setServiceTitle] = useState("");
  const [serviceDesc, setServiceDesc] = useState("");
  const [priceMinBrl, setPriceMinBrl] = useState("");
  const [priceMaxBrl, setPriceMaxBrl] = useState("");
  const [isQuoteOnly, setIsQuoteOnly] = useState(false);

  async function loadProfile() {
    setLoading(true);
    try {
      const data = await api.getMyVendor();
      setShowcase(data);
      setCompanyName(data.vendor.company_name);
      setDescription(data.vendor.description);
      setCity(data.vendor.city);
      setState(data.vendor.state);
      setServiceCities(data.vendor.service_cities.join(", "));
      setTags(data.vendor.tags.join(", "));
      setMinGuests(data.vendor.min_guests);
      setMaxGuests(data.vendor.max_guests);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setShowcase(null);
      } else if (err instanceof ApiError) {
        setFeedback({ kind: "error", text: err.message });
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProfile();
  }, []);

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    setFeedback(null);
    try {
      await api.saveMyVendor({
        company_name: companyName,
        description,
        city,
        state,
        service_cities: serviceCities
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        tags: tags
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        min_guests: Number(minGuests),
        max_guests: Number(maxGuests),
      });
      setFeedback({
        kind: "ok",
        text: "Perfil salvo! Novos cadastros ou correções seguem para aprovação do Admin.",
      });
      await loadProfile();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Falha ao salvar perfil.",
      });
    }
  }

  async function handleAddService(e: FormEvent) {
    e.preventDefault();
    setFeedback(null);
    const minCents = isQuoteOnly ? null : parseBrlToCents(priceMinBrl);
    const maxCents = isQuoteOnly ? null : parseBrlToCents(priceMaxBrl);
    if (!isQuoteOnly && minCents === null) {
      setFeedback({
        kind: "error",
        text: "Informe o valor mínimo em R$ ou marque 'Sob consulta'.",
      });
      return;
    }

    try {
      await api.addService({
        category_slug: categorySlug,
        title: serviceTitle,
        description: serviceDesc,
        price_min_cents: minCents,
        price_max_cents: maxCents,
        is_quote_only: isQuoteOnly,
      });
      setServiceTitle("");
      setServiceDesc("");
      setPriceMinBrl("");
      setPriceMaxBrl("");
      setIsQuoteOnly(false);
      setFeedback({ kind: "ok", text: "Serviço adicionado ao catálogo." });
      await loadProfile();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Falha ao adicionar serviço.",
      });
    }
  }

  async function handleDeleteService(serviceId: number) {
    setFeedback(null);
    try {
      await api.deleteService(serviceId);
      await loadProfile();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Erro ao remover serviço.",
      });
    }
  }

  async function handlePhotoUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setFeedback(null);
    try {
      await api.uploadPhoto(file);
      setFeedback({ kind: "ok", text: "Foto enviada com sucesso." });
      await loadProfile();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Erro no upload da foto.",
      });
    } finally {
      e.target.value = "";
    }
  }

  async function handleDeletePhoto(mediaId: number) {
    setFeedback(null);
    try {
      await api.deletePhoto(mediaId);
      await loadProfile();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Erro ao remover foto.",
      });
    }
  }

  if (loading) {
    return <p className="muted">Carregando painel do fornecedor...</p>;
  }

  const statusBadge =
    showcase?.vendor.approval_status === "approved"
      ? { cls: "badge-ok", label: "Aprovado (visível no matching)" }
      : showcase?.vendor.approval_status === "rejected"
        ? { cls: "badge-danger", label: "Reprovado (edite e salve para reenviar)" }
        : { cls: "badge-warn", label: "Pendente de aprovação do Admin" };

  return (
    <div className="stack">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <div>
          <h1 style={{ margin: "0 0 4px" }}>Painel do Fornecedor</h1>
          <p className="muted" style={{ margin: 0 }}>
            Cadastre seus dados comerciais, serviços e até 10 fotos (JPEG, PNG ou WebP ≤ 5 MB).
          </p>
        </div>
        {showcase && <span className={`badge ${statusBadge.cls}`}>{statusBadge.label}</span>}
      </div>

      {showcase?.vendor.approval_status === "rejected" && showcase.vendor.rejection_reason && (
        <div className="alert alert-error">
          <strong>Motivo da reprovação:</strong> {showcase.vendor.rejection_reason}
        </div>
      )}

      {feedback && (
        <div className={`alert ${feedback.kind === "ok" ? "alert-ok" : "alert-error"}`}>
          {feedback.text}
        </div>
      )}

      <form className="card stack" onSubmit={handleSaveProfile}>
        <h2 style={{ margin: 0, fontSize: 18 }}>1. Perfil Comercial</h2>
        <div className="grid-2">
          <div className="field">
            <label htmlFor="company">Nome da empresa</label>
            <input
              id="company"
              required
              minLength={2}
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="Ex.: Espaço Indaiá Corporativo"
            />
          </div>
          <div className="row">
            <div className="field" style={{ flex: 2 }}>
              <label htmlFor="city">Cidade base</label>
              <input
                id="city"
                required
                value={city}
                onChange={(e) => setCity(e.target.value)}
              />
            </div>
            <div className="field" style={{ width: 80 }}>
              <label htmlFor="state">UF</label>
              <input
                id="state"
                required
                maxLength={2}
                value={state}
                onChange={(e) => setState(e.target.value.toUpperCase())}
              />
            </div>
          </div>
        </div>

        <div className="field">
          <label htmlFor="desc">Descrição institucional</label>
          <textarea
            id="desc"
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Descreva diferenciais, estrutura e experiência com eventos corporativos."
          />
        </div>

        <div className="grid-2">
          <div className="field">
            <label htmlFor="cities">Cidades atendidas (separadas por vírgula)</label>
            <input
              id="cities"
              value={serviceCities}
              onChange={(e) => setServiceCities(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="tags">Tags / Diferenciais (separadas por vírgula)</label>
            <input
              id="tags"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="telao-led, coffee-break, estacionamento"
            />
          </div>
        </div>

        <div className="grid-2">
          <div className="field">
            <label htmlFor="minG">Mínimo de convidados</label>
            <input
              id="minG"
              type="number"
              min={1}
              required
              value={minGuests}
              onChange={(e) => setMinGuests(Number(e.target.value))}
            />
          </div>
          <div className="field">
            <label htmlFor="maxG">Máximo de convidados</label>
            <input
              id="maxG"
              type="number"
              min={1}
              required
              value={maxGuests}
              onChange={(e) => setMaxGuests(Number(e.target.value))}
            />
          </div>
        </div>

        <div>
          <button type="submit" className="btn btn-primary">
            Salvar Perfil Comercial
          </button>
        </div>
      </form>

      {showcase && (
        <>
          <section className="card stack">
            <h2 style={{ margin: 0, fontSize: 18 }}>2. Serviços e Pacotes</h2>
            <form className="stack" onSubmit={handleAddService}>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="cat">Categoria oficial</label>
                  <select
                    id="cat"
                    value={categorySlug}
                    onChange={(e) => setCategorySlug(e.target.value)}
                  >
                    {CORPORATE_CATEGORIES.map((c) => (
                      <option key={c.slug} value={c.slug}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="svcTitle">Título do serviço/pacote</label>
                  <input
                    id="svcTitle"
                    required
                    minLength={3}
                    value={serviceTitle}
                    onChange={(e) => setServiceTitle(e.target.value)}
                    placeholder="Ex.: Locação Auditório + Telão LED"
                  />
                </div>
              </div>

              <div className="row">
                <label className="row" style={{ fontSize: 14, cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={isQuoteOnly}
                    onChange={(e) => setIsQuoteOnly(e.target.checked)}
                  />
                  Preço sob consulta
                </label>
              </div>

              {!isQuoteOnly && (
                <div className="grid-2">
                  <div className="field">
                    <label htmlFor="pmin">Valor mínimo estimado (R$)</label>
                    <input
                      id="pmin"
                      value={priceMinBrl}
                      onChange={(e) => setPriceMinBrl(e.target.value)}
                      placeholder="Ex.: 8000,00"
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="pmax">Valor máximo estimado (R$, opcional)</label>
                    <input
                      id="pmax"
                      value={priceMaxBrl}
                      onChange={(e) => setPriceMaxBrl(e.target.value)}
                      placeholder="Ex.: 15000,00"
                    />
                  </div>
                </div>
              )}

              <div>
                <button type="submit" className="btn btn-accent">
                  Adicionar Serviço
                </button>
              </div>
            </form>

            {showcase.services.length > 0 && (
              <div className="stack">
                {showcase.services.map((s) => (
                  <div
                    key={s.id}
                    className="row"
                    style={{
                      justifyContent: "space-between",
                      borderTop: "1px solid var(--border)",
                      paddingTop: 12,
                    }}
                  >
                    <div>
                      <strong>{s.title}</strong>{" "}
                      <span className="badge badge-ok">{s.category_slug}</span>
                      <div className="muted">
                        {s.is_quote_only || s.price_min_cents === null
                          ? "Sob consulta"
                          : s.price_max_cents
                            ? `${formatCurrencyBRL(s.price_min_cents)} – ${formatCurrencyBRL(s.price_max_cents)}`
                            : `A partir de ${formatCurrencyBRL(s.price_min_cents)}`}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={() => handleDeleteService(s.id)}
                    >
                      Remover
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card stack">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>
                3. Galeria de Fotos ({showcase.media.length}/10)
              </h2>
              <label className="btn btn-secondary">
                Enviar foto
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handlePhotoUpload}
                  style={{ display: "none" }}
                />
              </label>
            </div>

            {showcase.media.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>
                Nenhuma foto enviada ainda. A primeira foto será definida como capa.
              </p>
            ) : (
              <div className="stack">
                {showcase.media.map((m) => (
                  <div
                    key={m.id}
                    className="row"
                    style={{
                      justifyContent: "space-between",
                      borderTop: "1px solid var(--border)",
                      paddingTop: 10,
                    }}
                  >
                    <div className="row">
                      <code style={{ fontSize: 13 }}>{m.object_key}</code>
                      {m.is_cover && <span className="badge badge-ok">Capa</span>}
                    </div>
                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={() => handleDeletePhoto(m.id)}
                    >
                      Excluir
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
