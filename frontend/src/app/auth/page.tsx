"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ApiError, api } from "@/lib/api";

export default function AuthPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"client" | "vendor">("client");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user =
        mode === "login"
          ? await api.login({ email, password })
          : await api.register({ email, password, role });

      if (user.role === "vendor") router.push("/fornecedor");
      else if (user.role === "admin") router.push("/admin");
      else router.push("/briefing");
      router.refresh();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Erro inesperado ao autenticar."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ maxWidth: 440, margin: "24px auto" }} className="stack">
      <div>
        <h1 style={{ margin: "0 0 6px" }}>
          {mode === "login" ? "Entrar no FINDENHUB" : "Criar conta"}
        </h1>
        <p className="muted" style={{ margin: 0 }}>
          Sessão protegida via cookie HttpOnly.
        </p>
      </div>

      <div className="row">
        <button
          type="button"
          className={`btn ${mode === "login" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => {
            setMode("login");
            setError(null);
          }}
        >
          Entrar
        </button>
        <button
          type="button"
          className={`btn ${mode === "register" ? "btn-primary" : "btn-secondary"}`}
          onClick={() => {
            setMode("register");
            setError(null);
          }}
        >
          Criar conta
        </button>
      </div>

      <form className="card stack" onSubmit={handleSubmit}>
        {error && <div className="alert alert-error">{error}</div>}

        <div className="field">
          <label htmlFor="email">E-mail corporativo</label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="nome@empresa.com.br"
          />
        </div>

        <div className="field">
          <label htmlFor="password">Senha (mínimo 8 caracteres)</label>
          <input
            id="password"
            type="password"
            required
            minLength={8}
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>

        {mode === "register" && (
          <div className="field">
            <label htmlFor="role">Tipo de conta</label>
            <select
              id="role"
              value={role}
              onChange={(e) => setRole(e.target.value as "client" | "vendor")}
            >
              <option value="client">Contratante (organizo eventos)</option>
              <option value="vendor">Fornecedor (ofereço serviços/espaços)</option>
            </select>
          </div>
        )}

        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading
            ? "Processando..."
            : mode === "login"
              ? "Entrar"
              : "Criar conta"}
        </button>
      </form>
    </div>
  );
}
