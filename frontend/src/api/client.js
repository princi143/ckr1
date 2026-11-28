const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const WS_BASE_URL = BASE_URL.replace(/^http/, "ws");

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: options.body instanceof FormData ? {} : { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      /* ignore */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  baseUrl: BASE_URL,
  wsUrl: (path) => `${WS_BASE_URL}${path}`,

  health: () => request("/api/health"),
  dashboardSummary: () => request("/api/dashboard/summary"),

  // Zones
  listZones: () => request("/api/zones"),
  createZone: (zone) => request("/api/zones", { method: "POST", body: JSON.stringify(zone) }),
  updateZone: (id, zone) => request(`/api/zones/${id}`, { method: "PUT", body: JSON.stringify(zone) }),
  deleteZone: (id) => request(`/api/zones/${id}`, { method: "DELETE" }),
  toggleZone: (id) => request(`/api/zones/${id}/toggle`, { method: "PATCH" }),

  // Gesture
  analyzeGestureFrame: (image_base64, source = "webcam-0") =>
    request("/api/gesture/frame", { method: "POST", body: JSON.stringify({ image_base64, source }) }),

  // Detection
  analyzeDetectionFrame: (image_base64, source = "webcam-0") =>
    request("/api/detection/frame", { method: "POST", body: JSON.stringify({ image_base64, source }) }),

  // Coverage reliability
  analyzeCoverageFrame: (image_base64, source = "webcam-0") =>
    request("/api/coverage/frame", { method: "POST", body: JSON.stringify({ image_base64, source }) }),

  // Personnel
  listPersonnel: () => request("/api/personnel"),
  enrollPersonnel: (formData) => request("/api/personnel/enroll", { method: "POST", body: formData }),
  deletePersonnel: (id) => request(`/api/personnel/${id}`, { method: "DELETE" }),
  retrainPersonnel: () => request("/api/personnel/retrain", { method: "POST" }),
  identifyFrame: (image_base64, source = "webcam-0") =>
    request("/api/personnel/identify", { method: "POST", body: JSON.stringify({ image_base64, source }) }),

  // Video
  uploadVideo: (formData) => request("/api/video/upload", { method: "POST", body: formData }),
  listVideoJobs: () => request("/api/video/jobs"),
  getVideoJob: (id) => request(`/api/video/jobs/${id}`),
  downloadVideoUrl: (id) => `${BASE_URL}/api/video/jobs/${id}/download`,

  // Events
  listEvents: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/events${qs ? `?${qs}` : ""}`);
  },
};
