"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type UserResponse } from "@/lib/api";

export function Navbar() {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<UserResponse | null>(null);

  useEffect(() => {
    let active = true;
    api
      .me()
      .then((u) => {
        if (active) setUser(u);
      })
      .catch(() => {
        if (active) setUser(null);
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  async function handleLogout() {
    await api.logout().catch(() => {});
    setUser(null);
    router.push("/auth");
  }

  return (
    <header className="nav">
      <div className="nav-inner">
        <Link href="/" className="brand">
          FINDENHUB
        </Link>

        <nav className="nav-links" aria-label="Navegação principal">
          <Link href="/briefing">Briefing &amp; Match</Link>
          <Link href="/fornecedor">Fornecedor</Link>
          <Link href="/admin">Admin</Link>
          {user ? (
            <>
              <span className="badge badge-ok">
                {user.role} · {user.email}
              </span>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleLogout}
              >
                Sair
              </button>
            </>
          ) : (
            <Link href="/auth" className="btn btn-primary">
              Entrar
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
