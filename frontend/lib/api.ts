const BASE_URL = "/api"

async function api(path: string, method = "GET", body: object | null = null) {
  const token = localStorage.getItem("token")

  const res = await fetch(BASE_URL + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`
    },
    body: body ? JSON.stringify(body) : null,
  })

  if (res.status === 401) {
    window.location.href = "/login"
    return
  }

  return res.json()
}

export const chatApi = {
  getSessions: () => api("/chat/sessions"),
  getMessages: (sessionId: number, skip: number = 0) => api(`/chat/sessions/${sessionId}/messages?skip=${skip}&limit=20`),
  createSession: (title: string) => api("/chat/sessions", "POST", { title }),
  saveMessage: (sessionId: number, role: string, content: string) => api(`/chat/sessions/${sessionId}/messages`, "POST", { role, content }),
  renameSession: (sessionId: number, title: string) => api(`/chat/${sessionId}`, "PUT", { title }),
  deleteSession: (sessionId: number) => api(`/chat/${sessionId}`, "DELETE"),
}