import Link from "next/link";

export default function HomePage() {
  return (
    <div className="stack" style={{ gap: 28, paddingTop: 20 }}>
      <section className="stack" style={{ gap: 12 }}>
        <span className="badge badge-ok" style={{ alignSelf: "flex-start" }}>
          PILOTO CORPORATIVO · INDAIATUBA &amp; CAMPINAS (SP)
        </span>
        <h1 style={{ fontSize: 38, lineHeight: 1.12, margin: 0 }}>
          Organize eventos corporativos sem repetir briefing no WhatsApp.
        </h1>
        <p className="muted" style={{ fontSize: 17, maxWidth: 640, margin: 0 }}>
          Para PMEs e médias empresas (20 a 300 pessoas): descreva seu evento em
          2 minutos, veja fornecedores aprovados com score de compatibilidade
          explicável e prepare suas cotações em um só lugar.
        </p>

        <div className="row" style={{ marginTop: 8 }}>
          <Link href="/briefing" className="btn btn-primary">
            Criar Briefing Corporativo
          </Link>
          <Link href="/fornecedor" className="btn btn-secondary">
            Cadastrar como Fornecedor
          </Link>
        </div>
      </section>

      <section className="grid-3">
        <div className="card">
          <h2 style={{ fontSize: 16, marginTop: 0 }}>1. Briefing Estruturado</h2>
          <p className="muted" style={{ marginBottom: 0 }}>
            Cidade, data, convidados, orçamento total e prioridades nas 8
            categorias corporativas oficiais.
          </p>
        </div>

        <div className="card">
          <h2 style={{ fontSize: 16, marginTop: 0 }}>2. Matching Explicável</h2>
          <p className="muted" style={{ marginBottom: 0 }}>
            Score 0–100 transparente mostrando exatamente por que cada fornecedor
            aprovado combina com o seu evento.
          </p>
        </div>

        <div className="card">
          <h2 style={{ fontSize: 16, marginTop: 0 }}>3. Curadoria Real</h2>
          <p className="muted" style={{ marginBottom: 0 }}>
            Todo fornecedor passa por aprovação administrativa antes de aparecer
            nos resultados de busca.
          </p>
        </div>
      </section>
    </div>
  );
}
