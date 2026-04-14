export function getApiBaseUrl() {
  const url = process.env.NEXT_PUBLIC_API_URL;
  return (url && url.trim()) || "http://localhost:8080";
}

