from bs4 import BeautifulSoup
import requests

url = "https://www.sii.cl/valores_y_fechas/dolar/dolar2026.htm"
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-CL,es;q=0.9,en;q=0.8",
}

resp = requests.get(url, headers=headers, timeout=20)
print("Status:", resp.status_code)
print("URL final:", resp.url)
print("Tamaño HTML:", len(resp.text))
print("Primeros 600 caracteres:\n", resp.text[:600])

soup = BeautifulSoup(resp.text, "html.parser")
tablas = soup.find_all("table")
print("\nCantidad de <table>:", len(tablas))

for idx, tabla in enumerate(tablas[:5]):
  print(f"\n--- Tabla {idx} ---")
  for tr in tabla.find_all("tr")[:6]:
    celdas = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
    print("  Fila:", celdas)