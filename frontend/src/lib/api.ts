export type UserRole = "client" | "vendor" | "admin";

export interface UserResponse {
  id: number;
  email: string;
  role: UserRole;
}

export interface VendorProfile {
  id: number;
  company_name: string;
  description: string;
  city: string;
  state: string;
  service_cities: string[];
  tags: string[];
  min_guests: number;
  max_guests: number;
  approval_status: "pending" | "approved" | "rejected";
  rejection_reason: string | null;
}

export interface VendorServiceItem {
  id: number;
  category_slug: string;
  title: string;
  description: string;
  price_min_cents: number | null;
  price_max_cents: number | null;
  is_quote_only: boolean;
}

export interface VendorMediaItem {
  id: number;
  object_key: string;
  content_type: string;
  sort_order: number;
  is_cover: boolean;
}

export interface VendorShowcase {
  vendor: VendorProfile;
  services: VendorServiceItem[];
  media: VendorMediaItem[];
}

export interface EventProject {
  id: number;
  title: string;
  event_type: string;
  city: string;
  state: string;
  event_date: string | null;
  guest_count: number;
  total_budget_cents: number;
  category_slugs: string[];
  priorities: string[];
}

export interface MatchItem {
  vendor_id: number;
  company_name: string;
  score: number;
  match_reasons: string[];
  mismatch_warnings: string[];
}

export interface ProjectMatches {
  project: EventProject;
  matches_by_category: Record<string, MatchItem[]>;
}

export const CORPORATE_CATEGORIES: ReadonlyArray<{ slug: string; label: string }> = [
  { slug: "espaco", label: "Espaço" },
  { slug: "gastronomia", label: "Gastronomia" },
  { slug: "bebidas", label: "Bebidas" },
  { slug: "audiovisual", label: "Audiovisual" },
  { slug: "decoracao", label: "Decoração" },
  { slug: "entretenimento", label: "Entretenimento" },
  { slug: "seguranca", label: "Segurança" },
  { slug: "logistica", label: "Logística" },
];

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = isFormData
    ? {}
    : { "Content-Type": "application/json" };

  const res = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: "include",
    headers: { ...headers, ...(init?.headers as Record<string, string> | undefined) },
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : "Não foi possível concluir a requisição.";
    throw new ApiError(res.status, detail);
  }
  return data as T;
}

export function formatCurrencyBRL(cents: number): string {
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  }).format(cents / 100);
}

export function parseBrlToCents(raw: string): number | null {
  const cleaned = raw.replace(/R\$/gi, "").replace(/\s/g, "").trim();
  if (!cleaned) return null;

  let normalized: string;
  if (cleaned.includes(",")) {
    // Formato BR: pontos são separadores de milhar e vírgula é decimal (ex.: 45.000,50).
    normalized = cleaned.replace(/\./g, "").replace(",", ".");
  } else if (/^\d+\.\d{1,2}$/.test(cleaned)) {
    // Formato decimal com ponto e 1-2 casas (ex.: 45000.50).
    normalized = cleaned;
  } else if (/^\d{1,3}(\.\d{3})+$/.test(cleaned)) {
    // Formato inteiro com separador de milhar BR (ex.: 45.000).
    normalized = cleaned.replace(/\./g, "");
  } else if (/^\d+$/.test(cleaned)) {
    normalized = cleaned;
  } else {
    return null;
  }

  const value = Number(normalized);
  if (!Number.isFinite(value) || value < 0) return null;
  return Math.round(value * 100);
}

export const api = {
  // Identity
  me: () => request<UserResponse>("/auth/me"),
  register: (payload: { email: string; password: string; role: "client" | "vendor" }) =>
    request<UserResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    request<UserResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),

  // Catalog
  getMyVendor: () => request<VendorShowcase>("/vendors/me"),
  saveMyVendor: (payload: Omit<VendorProfile, "id" | "approval_status" | "rejection_reason">) =>
    request<VendorProfile>("/vendors/me", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  addService: (payload: Omit<VendorServiceItem, "id">) =>
    request<VendorServiceItem>("/vendors/me/services", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteService: (serviceId: number) =>
    request<void>(`/vendors/me/services/${serviceId}`, { method: "DELETE" }),
  uploadPhoto: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<VendorMediaItem>("/vendors/me/media", {
      method: "POST",
      body: form,
    });
  },
  deletePhoto: (mediaId: number) =>
    request<void>(`/vendors/me/media/${mediaId}`, { method: "DELETE" }),

  // Admin
  listAdminVendors: (status: "pending" | "approved" | "rejected") =>
    request<VendorProfile[]>(`/admin/vendors?status=${status}`),
  decideApproval: (
    vendorId: number,
    payload: { status: "approved" | "rejected"; rejection_reason?: string }
  ) =>
    request<VendorProfile>(`/admin/vendors/${vendorId}/approval`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Briefing & Matching
  listProjects: () => request<EventProject[]>("/projects"),
  createProject: (payload: Omit<EventProject, "id">) =>
    request<EventProject>("/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getProjectMatches: (projectId: number) =>
    request<ProjectMatches>(`/projects/${projectId}/matches`),
};
