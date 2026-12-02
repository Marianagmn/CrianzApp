export function tomarTokenDeEnlace() {
    const fragmento = window.location.hash.slice(1);
    const valores = new URLSearchParams(fragmento).getAll("token");
    if (fragmento) {
        window.history.replaceState(null, "", window.location.pathname + window.location.search);
    }
    if (valores.length === 1 && /^[A-Za-z0-9_-]{43}$/.test(valores[0])) {
        return valores[0];
    }
    return null;
}
