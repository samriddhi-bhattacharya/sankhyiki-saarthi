export const API_BASE =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:5000" : "https://sankhyiki-saarthi-backend.onrender.com");
export const authHeaders = () => ({
  Authorization: "Bearer " + localStorage.getItem("sankhyiki_token"),
});
