from datetime import datetime
import json
import re
import time
from bs4 import BeautifulSoup
import openpyxl
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
import requests

MESES = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def limpiar_numero(texto: str) -> float | None:
    """Convierte un string numérico (ej: '1.034,97', '977.05' o '1,034.97') a float."""
    if not texto:
        return None
    limpio = re.sub(r"[^\d,.-]", "", texto.strip())
    if not limpio or limpio in {".", ",", "-"}:
        return None

    if "," in limpio and "." in limpio:
        if limpio.rfind(",") > limpio.rfind("."):
            limpio = limpio.replace(".", "").replace(",", ".")
        else:
            limpio = limpio.replace(",", "")
    elif "," in limpio:
        partes = limpio.split(",")
        if len(partes) == 2 and len(partes[1]) <= 4:
            limpio = limpio.replace(",", ".")
        else:
            limpio = limpio.replace(",", "")
    elif limpio.count(".") > 1:
        limpio = limpio.replace(".", "")

    try:
        return float(limpio)
    except ValueError:
        return None


def detectar_mes_cercano(tabla, indice_tabla: int) -> int | None:
    """Detecta el mes (1-12) buscando en elementos previos a la tabla o por posición."""
    prev = tabla
    for _ in range(5):
        prev = prev.find_previous(["h1", "h2", "h3", "h4", "h5", "p", "div", "span"])
        if not prev:
            break
        texto_prev = prev.get_text(" ", strip=True).lower()
        if 0 < len(texto_prev) <= 60:
            for nombre_mes, num_mes in MESES.items():
                if re.search(rf"\b{nombre_mes}\b", texto_prev):
                    return num_mes

    if 0 <= indice_tabla < 12:
        return indice_tabla + 1

    return None


def extraer_anio(anio: int, session: requests.Session) -> list[dict]:
    """Extrae los valores diarios del dólar para un año específico desde el SII."""
    url = f"https://www.sii.cl/valores_y_fechas/dolar/dolar{anio}.htm"
    registros = []

    try:
        resp = session.get(url, timeout=20)
        if resp.status_code != 200:
            print(f"[Aviso] Año {anio}: HTTP {resp.status_code} ({url})")
            return registros
        resp.encoding = resp.apparent_encoding or "utf-8"
    except requests.RequestException as e:
        print(f"[Error] Año {anio}: {e}")
        return registros

    soup = BeautifulSoup(resp.text, "html.parser")
    tablas = soup.find_all("table")

    for idx_tabla, tabla in enumerate(tablas):
        mes_detectado = detectar_mes_cercano(tabla, idx_tabla)
        if not mes_detectado:
            continue

        for fila in tabla.find_all("tr"):
            celdas = [c.get_text(" ", strip=True) for c in fila.find_all(["td", "th"])]
            if not celdas:
                continue

            for i in range(0, len(celdas) - 1, 2):
                dia_txt = celdas[i].strip()
                val_txt = celdas[i + 1].strip()

                if dia_txt.isdigit() and val_txt:
                    dia = int(dia_txt)
                    valor = limpiar_numero(val_txt)
                    if valor is not None and 1 <= dia <= 31:
                        try:
                            fecha = datetime(anio, mes_detectado, dia)
                            registros.append({
                                "Fecha": fecha,
                                "Año": anio,
                                "Mes": mes_detectado,
                                "Valor_CLP": valor,
                            })
                        except ValueError:
                            pass

    return registros


def obtener_serie_historica(anio_inicio: int = 2000, anio_fin: int | None = None) -> pd.DataFrame:
    """Obtiene, limpia y ordena la serie diaria desde anio_inicio hasta hoy."""
    if anio_fin is None:
        anio_fin = datetime.now().year

    hoy = datetime.now().replace(hour=23, minute=59, second=59)
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            " (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-CL,es;q=0.9,en;q=0.8",
    })

    todos_los_datos = []
    for anio in range(anio_inicio, anio_fin + 1):
        datos_anio = extraer_anio(anio, session)
        print(f"Año {anio}: {len(datos_anio)} registros extraídos.")
        todos_los_datos.extend(datos_anio)
        time.sleep(0.25)

    if not todos_los_datos:
        raise RuntimeError(
            "No se pudieron extraer datos del SII. Verifica conexión o disponibilidad."
        )

    df = pd.DataFrame(todos_los_datos)
    df = df[df["Fecha"] <= hoy].copy()
    df = df.drop_duplicates(subset=["Fecha"]).sort_values("Fecha").reset_index(drop=True)
    df["Var_Diaria_Pct"] = df["Valor_CLP"].pct_change() * 100
    df["Var_Acum_Desde_Inicio_Pct"] = ((df["Valor_CLP"] / df["Valor_CLP"].iloc[0]) - 1) * 100
    return df


def construir_analisis_anual(df: pd.DataFrame) -> pd.DataFrame:
    """Calcula métricas anuales y variación respecto al año anterior."""
    anual = (
        df.groupby("Año", as_index=False)
        .agg(
            Dias_Observados=("Valor_CLP", "count"),
            Valor_Inicial=("Valor_CLP", "first"),
            Valor_Cierre=("Valor_CLP", "last"),
            Promedio_Anual=("Valor_CLP", "mean"),
            Minimo_Anual=("Valor_CLP", "min"),
            Maximo_Anual=("Valor_CLP", "max"),
        )
        .sort_values("Año")
        .reset_index(drop=True)
    )

    anual["Var_Cierre_Vs_Anterior_Pct"] = anual["Valor_Cierre"].pct_change() * 100
    anual["Var_Promedio_Vs_Anterior_Pct"] = anual["Promedio_Anual"].pct_change() * 100
    anual["Amplitud_Anual_CLP"] = anual["Maximo_Anual"] - anual["Minimo_Anual"]
    return anual


def construir_resumen_ejecutivo(df: pd.DataFrame, anual: pd.DataFrame) -> list[tuple[str, str]]:
    """Genera hallazgos clave y métricas ejecutivas."""
    fecha_ini = df["Fecha"].iloc[0].strftime("%d-%m-%Y")
    fecha_fin = df["Fecha"].iloc[-1].strftime("%d-%m-%Y")
    val_ini = df["Valor_CLP"].iloc[0]
    val_fin = df["Valor_CLP"].iloc[-1]
    var_total_pct = ((val_fin / val_ini) - 1) * 100
    var_total_clp = val_fin - val_ini

    idx_max = df["Valor_CLP"].idxmax()
    idx_min = df["Valor_CLP"].idxmin()
    max_val = df.loc[idx_max, "Valor_CLP"]
    max_fecha = df.loc[idx_max, "Fecha"].strftime("%d-%m-%Y")
    min_val = df.loc[idx_min, "Valor_CLP"]
    min_fecha = df.loc[idx_min, "Fecha"].strftime("%d-%m-%Y")

    prom_hist = df["Valor_CLP"].mean()
    mediana_hist = df["Valor_CLP"].median()

    anual_validos = anual.dropna(subset=["Var_Cierre_Vs_Anterior_Pct"])
    mayor_alza = anual_validos.loc[anual_validos["Var_Cierre_Vs_Anterior_Pct"].idxmax()]
    mayor_caida = anual_validos.loc[anual_validos["Var_Cierre_Vs_Anterior_Pct"].idxmin()]

    tendencia_general = (
        "Alcista de largo plazo (depreciación del peso chileno frente al USD)"
        if var_total_pct > 0
        else "Bajista de largo plazo"
    )

    return [
        ("Período analizado", f"{fecha_ini} al {fecha_fin}"),
        ("Total de registros diarios", f"{len(df):,}"),
        ("Valor inicial de la serie", f"${val_ini:,.2f} CLP ({fecha_ini})"),
        ("Último valor registrado", f"${val_fin:,.2f} CLP ({fecha_fin})"),
        ("Variación nominal acumulada", f"{var_total_clp:+,.2f} CLP ({var_total_pct:+.2f}%)"),
        ("Promedio histórico", f"${prom_hist:,.2f} CLP"),
        ("Mediana histórica", f"${mediana_hist:,.2f} CLP"),
        ("Máximo histórico", f"${max_val:,.2f} CLP el {max_fecha}"),
        ("Mínimo histórico", f"${min_val:,.2f} CLP el {min_fecha}"),
        (
            "Mayor alza anual (cierre vs. año anterior)",
            f"{int(mayor_alza['Año'])} ({mayor_alza['Var_Cierre_Vs_Anterior_Pct']:+.2f}%)",
        ),
        (
            "Mayor caída anual (cierre vs. año anterior)",
            f"{int(mayor_caida['Año'])} ({mayor_caida['Var_Cierre_Vs_Anterior_Pct']:+.2f}%)",
        ),
        ("Diagnóstico de tendencia", tendencia_general),
    ]


def ajustar_anchos(ws, min_ancho: int = 14, max_ancho: int = 42):
    """Ajusta automáticamente el ancho de las columnas."""
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val_str = "" if cell.value is None else str(cell.value)
            if val_str.startswith("="):
                val_str = "123,456.78"
            max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(min_ancho, min(max_ancho, max_len + 4))


def exportar_a_libreoffice(
    df: pd.DataFrame,
    anual: pd.DataFrame,
    resumen: list[tuple[str, str]],
    archivo_salida: str = "dolar_sii_libreoffice.xlsx",
):
    """Genera una planilla .xlsx optimizada para LibreOffice Calc."""
    wb = openpyxl.Workbook()

    fill_header = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    fill_zebra = PatternFill(start_color="F4F7FA", end_color="F4F7FA", fill_type="solid")
    font_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_titulo = Font(name="Calibri", size=14, bold=True, color="1F4E78")
    font_subtitulo = Font(name="Calibri", size=11, bold=True, color="2F5597")
    font_normal = Font(name="Calibri", size=10, color="000000")
    font_bold = Font(name="Calibri", size=10, bold=True, color="000000")
    borde_suave = Border(
        left=Side(style="thin", color="D9E1E8"),
        right=Side(style="thin", color="D9E1E8"),
        top=Side(style="thin", color="D9E1E8"),
        bottom=Side(style="thin", color="D9E1E8"),
    )

    # --- HOJA 1: Resumen Ejecutivo ---
    ws_res = wb.active
    ws_res.title = "Resumen_Ejecutivo"

    ws_res["A1"] = "RESUMEN EJECUTIVO — DÓLAR OBSERVADO SII"
    ws_res["A1"].font = font_titulo

    ws_res["A3"] = "Indicador / Métrica"
    ws_res["B3"] = "Resultado"
    for col_idx in (1, 2):
        celda = ws_res.cell(row=3, column=col_idx)
        celda.fill = fill_header
        celda.font = font_header
        celda.alignment = Alignment(horizontal="center" if col_idx == 2 else "left")

    fila_actual = 4
    for idx, (etiqueta, valor) in enumerate(resumen):
        c1 = ws_res.cell(row=fila_actual, column=1, value=etiqueta)
        c2 = ws_res.cell(row=fila_actual, column=2, value=valor)
        c1.font = font_bold
        c2.font = font_normal
        c2.alignment = Alignment(horizontal="right")
        c1.border = borde_suave
        c2.border = borde_suave
        if idx % 2 == 1:
            c1.fill = fill_zebra
            c2.fill = fill_zebra
        fila_actual += 1

    fila_actual += 1
    ws_res.cell(row=fila_actual, column=1, value="Síntesis de Tendencia Histórica").font = font_subtitulo
    fila_actual += 1

    comentarios = [
        "1. Trayectoria de largo plazo: el tipo de cambio muestra una tendencia estructural alcista en el período disponible, con ciclos alternados de apreciación y depreciación del peso chileno.",
        "2. Ciclos de commodities y tipo de cambio: períodos de altos precios del cobre y entradas de capital tendieron a moderar el dólar, mientras que shocks externos e inflación impulsaron alzas relevantes.",
        "3. Compatibilidad con LibreOffice Calc: este archivo conserva formato numérico, bordes, filtros automáticos y gráfico nativo de evolución anual.",
    ]
    for comentario in comentarios:
        ws_res.cell(row=fila_actual, column=1, value=comentario).font = font_normal
        fila_actual += 1

    ajustar_anchos(ws_res, min_ancho=24, max_ancho=115)

    # --- HOJA 2: Análisis Anual ---
    ws_anu = wb.create_sheet(title="Analisis_Anual")
    encabezados_anu = [
        "Año",
        "Días Observados",
        "Valor Inicial",
        "Valor Cierre",
        "Promedio Anual",
        "Mínimo Anual",
        "Máximo Anual",
        "Amplitud Anual (CLP)",
        "Var. Cierre vs. Año Ant. (%)",
        "Var. Promedio vs. Año Ant. (%)",
    ]

    for col_idx, titulo in enumerate(encabezados_anu, start=1):
        celda = ws_anu.cell(row=1, column=col_idx, value=titulo)
        celda.fill = fill_header
        celda.font = font_header
        celda.alignment = Alignment(horizontal="center", wrap_text=True)

    for idx, row in anual.iterrows():
        r = idx + 2
        ws_anu.cell(row=r, column=1, value=int(row["Año"])).number_format = "0"
        ws_anu.cell(row=r, column=2, value=int(row["Dias_Observados"])).number_format = "#,##0"
        ws_anu.cell(row=r, column=3, value=round(float(row["Valor_Inicial"]), 2)).number_format = "#,##0.00"
        ws_anu.cell(row=r, column=4, value=round(float(row["Valor_Cierre"]), 2)).number_format = "#,##0.00"
        ws_anu.cell(row=r, column=5, value=round(float(row["Promedio_Anual"]), 2)).number_format = "#,##0.00"
        ws_anu.cell(row=r, column=6, value=round(float(row["Minimo_Anual"]), 2)).number_format = "#,##0.00"
        ws_anu.cell(row=r, column=7, value=round(float(row["Maximo_Anual"]), 2)).number_format = "#,##0.00"
        ws_anu.cell(row=r, column=8, value=round(float(row["Amplitud_Anual_CLP"]), 2)).number_format = "#,##0.00"

        c_var_c = ws_anu.cell(
            row=r,
            column=9,
            value=None if pd.isna(row["Var_Cierre_Vs_Anterior_Pct"]) else round(float(row["Var_Cierre_Vs_Anterior_Pct"]), 2),
        )
        c_var_c.number_format = "+0.00;-0.00;0.00"

        c_var_p = ws_anu.cell(
            row=r,
            column=10,
            value=None if pd.isna(row["Var_Promedio_Vs_Anterior_Pct"]) else round(float(row["Var_Promedio_Vs_Anterior_Pct"]), 2),
        )
        c_var_p.number_format = "+0.00;-0.00;0.00"

        for c_i in range(1, 11):
            celda = ws_anu.cell(row=r, column=c_i)
            celda.font = font_normal
            celda.border = borde_suave
            if idx % 2 == 1:
                celda.fill = fill_zebra

    ultima_fila_anu = len(anual) + 1
    ws_anu.auto_filter.ref = f"A1:J{ultima_fila_anu}"
    ws_anu.freeze_panes = "A2"

    grafico = LineChart()
    grafico.title = "Evolución del Dólar Promedio Anual (CLP)"
    grafico.style = 10
    grafico.y_axis.title = "Pesos Chilenos (CLP)"
    grafico.x_axis.title = "Año"
    grafico.width = 22
    grafico.height = 11

    datos_ref = Reference(ws_anu, min_col=5, min_row=1, max_col=5, max_row=ultima_fila_anu)
    categorias_ref = Reference(ws_anu, min_col=1, min_row=2, max_row=ultima_fila_anu)
    grafico.add_data(datos_ref, titles_from_data=True)
    grafico.set_categories(categorias_ref)
    ws_anu.add_chart(grafico, f"A{ultima_fila_anu + 3}")

    ajustar_anchos(ws_anu, min_ancho=15, max_ancho=28)

    # --- HOJA 3: Datos Diarios ---
    ws_dia = wb.create_sheet(title="Datos_Diarios")
    encabezados_dia = [
        "Fecha",
        "Año",
        "Mes",
        "Valor Dólar (CLP)",
        "Variación Diaria (%)",
        "Variación Acumulada Desde Inicio (%)",
    ]

    for col_idx, titulo in enumerate(encabezados_dia, start=1):
        celda = ws_dia.cell(row=1, column=col_idx, value=titulo)
        celda.fill = fill_header
        celda.font = font_header
        celda.alignment = Alignment(horizontal="center")

    for idx, row in df.iterrows():
        r = idx + 2
        c_fecha = ws_dia.cell(row=r, column=1, value=row["Fecha"].to_pydatetime())
        c_fecha.number_format = "yyyy-mm-dd"

        c_anio = ws_dia.cell(row=r, column=2, value=int(row["Año"]))
        c_anio.number_format = "0"

        c_mes = ws_dia.cell(row=r, column=3, value=int(row["Mes"]))
        c_mes.number_format = "00"

        c_val = ws_dia.cell(row=r, column=4, value=round(float(row["Valor_CLP"]), 2))
        c_val.number_format = "#,##0.00"

        c_vd = ws_dia.cell(
            row=r,
            column=5,
            value=None if pd.isna(row["Var_Diaria_Pct"]) else round(float(row["Var_Diaria_Pct"]), 4),
        )
        c_vd.number_format = "+0.00;-0.00;0.00"

        c_va = ws_dia.cell(
            row=r,
            column=6,
            value=round(float(row["Var_Acum_Desde_Inicio_Pct"]), 2),
        )
        c_va.number_format = "+0.00;-0.00;0.00"

        for c_i in range(1, 7):
            ws_dia.cell(row=r, column=c_i).font = font_normal

    ws_dia.auto_filter.ref = f"A1:F{len(df) + 1}"
    ws_dia.freeze_panes = "A2"
    ajustar_anchos(ws_dia, min_ancho=16, max_ancho=30)

    wb.save(archivo_salida)
    print(f"Archivo para LibreOffice Calc generado: {archivo_salida}")


def exportar_reporte_web_interactivo(
    df: pd.DataFrame,
    anual: pd.DataFrame,
    resumen: list[tuple[str, str]],
    archivo_html: str = "reporte_dolar_sii_interactivo.html",
):
    """Genera un dashboard HTML interactivo autocontenido con gráficos Plotly y filtros."""
    fechas_diarias = df["Fecha"].dt.strftime("%Y-%m-%d").tolist()
    valores_diarios = [round(float(v), 2) for v in df["Valor_CLP"].tolist()]
    var_acum = [round(float(v), 2) for v in df["Var_Acum_Desde_Inicio_Pct"].tolist()]

    anios_lista = [int(a) for a in anual["Año"].tolist()]
    prom_anual = [round(float(v), 2) for v in anual["Promedio_Anual"].tolist()]
    min_anual = [round(float(v), 2) for v in anual["Minimo_Anual"].tolist()]
    max_anual = [round(float(v), 2) for v in anual["Maximo_Anual"].tolist()]
    cierre_anual = [round(float(v), 2) for v in anual["Valor_Cierre"].tolist()]

    tarjetas_html = ""
    for k, v in resumen:
        tarjetas_html += f"""
        <div class="kpi-card">
            <div class="kpi-label">{k}</div>
            <div class="kpi-value">{v}</div>
        </div>
        """

    filas_anuales_html = ""
    for _, r in anual.iterrows():
        var_c = "-" if pd.isna(r["Var_Cierre_Vs_Anterior_Pct"]) else f"{r['Var_Cierre_Vs_Anterior_Pct']:+.2f}%"
        var_p = "-" if pd.isna(r["Var_Promedio_Vs_Anterior_Pct"]) else f"{r['Var_Promedio_Vs_Anterior_Pct']:+.2f}%"
        clase_c = ""
        if not pd.isna(r["Var_Cierre_Vs_Anterior_Pct"]):
            clase_c = "pos" if r["Var_Cierre_Vs_Anterior_Pct"] >= 0 else "neg"
        filas_anuales_html += f"""
        <tr>
            <td><strong>{int(r['Año'])}</strong></td>
            <td>{int(r['Dias_Observados'])}</td>
            <td>${r['Valor_Inicial']:,.2f}</td>
            <td>${r['Valor_Cierre']:,.2f}</td>
            <td><strong>${r['Promedio_Anual']:,.2f}</strong></td>
            <td>${r['Minimo_Anual']:,.2f}</td>
            <td>${r['Maximo_Anual']:,.2f}</td>
            <td>${r['Amplitud_Anual_CLP']:,.2f}</td>
            <td class="{clase_c}">{var_c}</td>
            <td>{var_p}</td>
        </tr>
        """

    datos_json = json.dumps({
        "fechas_diarias": fechas_diarias,
        "valores_diarios": valores_diarios,
        "var_acum": var_acum,
        "anios": anios_lista,
        "prom_anual": prom_anual,
        "min_anual": min_anual,
        "max_anual": max_anual,
        "cierre_anual": cierre_anual,
    })

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Reporte Interactivo — Dólar Observado SII</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
    :root {{
        --bg: #f4f6f9;
        --card: #ffffff;
        --primary: #1f4e78;
        --accent: #2b7bba;
        --text: #1e293b;
        --muted: #64748b;
        --border: #e2e8f0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
        margin: 0;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        background: var(--bg);
        color: var(--text);
        line-height: 1.5;
    }}
    header {{
        background: linear-gradient(135deg, #163a5f, #245b8f);
        color: white;
        padding: 28px 32px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }}
    header h1 {{ margin: 0 0 6px; font-size: 1.65rem; }}
    header p {{ margin: 0; opacity: 0.9; font-size: 0.95rem; }}
    .container {{ max-width: 1280px; margin: 24px auto; padding: 0 20px; }}
    .section-title {{
        font-size: 1.15rem;
        font-weight: 700;
        color: var(--primary);
        margin: 26px 0 14px;
        border-left: 4px solid var(--accent);
        padding-left: 10px;
    }}
    .kpi-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
        gap: 14px;
    }}
    .kpi-card {{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 10px;
        padding: 14px 16px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.04);
    }}
    .kpi-label {{ font-size: 0.8rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.4px; }}
    .kpi-value {{ font-size: 1.05rem; font-weight: 700; color: var(--text); margin-top: 4px; }}
    .chart-card {{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 18px;
        margin-bottom: 20px;
        box-shadow: 0 1px 6px rgba(0,0,0,0.05);
    }}
    .summary-box {{
        background: var(--card);
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 18px 22px;
        margin-bottom: 20px;
    }}
    .summary-box ul {{ margin: 8px 0 0; padding-left: 20px; }}
    .summary-box li {{ margin-bottom: 6px; }}
    .table-controls {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
        margin-bottom: 12px;
    }}
    input[type="text"] {{
        padding: 8px 12px;
        border: 1px solid #cbd5e1;
        border-radius: 8px;
        font-size: 0.92rem;
        width: 240px;
    }}
    button {{
        background: var(--primary);
        color: white;
        border: none;
        padding: 9px 14px;
        border-radius: 8px;
        cursor: pointer;
        font-weight: 600;
        font-size: 0.9rem;
    }}
    button:hover {{ background: #163a5f; }}
    .table-wrapper {{ overflow-x: auto; }}
    table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
    }}
    th, td {{
        padding: 10px 12px;
        border-bottom: 1px solid var(--border);
        text-align: right;
    }}
    th:first-child, td:first-child {{ text-align: center; }}
    th {{
        background: var(--primary);
        color: white;
        position: sticky;
        top: 0;
    }}
    tr:nth-child(even) {{ background: #f8fafc; }}
    .pos {{ color: #b91c1c; font-weight: 600; }}
    .neg {{ color: #15803d; font-weight: 600; }}
</style>
</head>
<body>
<header>
    <h1>Análisis Histórico del Dólar Observado (SII Chile)</h1>
    <p>Serie diaria extraída desde sii.cl • Generado el {datetime.now().strftime("%d-%m-%Y %H:%M")}</p>
</header>

<div class="container">
    <div class="section-title">Resumen Ejecutivo e Indicadores Clave</div>
    <div class="kpi-grid">
        {tarjetas_html}
    </div>

    <div class="section-title">Síntesis de Tendencia</div>
    <div class="summary-box">
        <ul>
            <li><strong>Tendencia estructural:</strong> El tipo de cambio exhibe una trayectoria alcista de largo plazo (depreciación nominal del peso chileno), intercalada con ciclos de corrección.</li>
            <li><strong>Volatilidad por ciclos:</strong> Los períodos de mayor amplitud anual coinciden con shocks financieros internacionales, variaciones en el precio del cobre y ajustes de política monetaria.</li>
            <li><strong>Interactividad:</strong> Puedes hacer zoom arrastrando sobre cualquier gráfico, activar/desactivar series haciendo clic en la leyenda y descargar los datos diarios en CSV.</li>
        </ul>
    </div>

    <div class="section-title">Evolución Diaria del Dólar Observado (CLP)</div>
    <div class="chart-card">
        <div id="grafico-diario" style="height: 430px;"></div>
    </div>

    <div class="section-title">Comparativa Anual: Promedio, Mínimo y Máximo</div>
    <div class="chart-card">
        <div id="grafico-anual" style="height: 420px;"></div>
    </div>

    <div class="section-title">Tabla de Resumen Anual</div>
    <div class="chart-card">
        <div class="table-controls">
            <input type="text" id="filtro-anio" placeholder="Filtrar por año (ej. 2024)..." onkeyup="filtrarTabla()">
            <button onclick="descargarCSV()">Descargar Serie Diaria (.CSV)</button>
        </div>
        <div class="table-wrapper">
            <table id="tabla-anual">
                <thead>
                    <tr>
                        <th>Año</th>
                        <th>Días Obs.</th>
                        <th>Inicial</th>
                        <th>Cierre</th>
                        <th>Promedio</th>
                        <th>Mínimo</th>
                        <th>Máximo</th>
                        <th>Amplitud</th>
                        <th>Var. Cierre</th>
                        <th>Var. Promedio</th>
                    </tr>
                </thead>
                <tbody>
                    {filas_anuales_html}
                </tbody>
            </table>
        </div>
    </div>
</div>

<script>
    const DATA = {datos_json};

    Plotly.newPlot('grafico-diario', [{{
        x: DATA.fechas_diarias,
        y: DATA.valores_diarios,
        type: 'scatter',
        mode: 'lines',
        name: 'Dólar Observado (CLP)',
        line: {{ color: '#1f4e78', width: 1.6 }},
        fill: 'tozeroy',
        fillcolor: 'rgba(31, 78, 120, 0.08)'
    }}], {{
        margin: {{ t: 20, r: 20, b: 45, l: 60 }},
        xaxis: {{
            title: 'Fecha',
            rangeselector: {{
                buttons: [
                    {{ count: 1, label: '1A', step: 'year', stepmode: 'backward' }},
                    {{ count: 3, label: '3A', step: 'year', stepmode: 'backward' }},
                    {{ count: 5, label: '5A', step: 'year', stepmode: 'backward' }},
                    {{ step: 'all', label: 'Todo' }}
                ]
            }},
            rangeslider: {{ visible: true }}
        }},
        yaxis: {{ title: 'Pesos Chilenos (CLP)' }},
        hovermode: 'x unified'
    }}, {{ responsive: true }});

    Plotly.newPlot('grafico-anual', [
        {{
            x: DATA.anios,
            y: DATA.max_anual,
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Máximo Anual',
            line: {{ color: '#dc2626', dash: 'dot', width: 1.8 }}
        }},
        {{
            x: DATA.anios,
            y: DATA.prom_anual,
            type: 'bar',
            name: 'Promedio Anual',
            marker: {{ color: 'rgba(43, 123, 186, 0.75)' }}
        }},
        {{
            x: DATA.anios,
            y: DATA.min_anual,
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Mínimo Anual',
            line: {{ color: '#16a34a', dash: 'dot', width: 1.8 }}
        }}
    ], {{
        margin: {{ t: 20, r: 20, b: 45, l: 60 }},
        xaxis: {{ title: 'Año', dtick: 1 }},
        yaxis: {{ title: 'Pesos Chilenos (CLP)' }},
        barmode: 'group',
        hovermode: 'x unified'
    }}, {{ responsive: true }});

    function filtrarTabla() {{
        const filtro = document.getElementById('filtro-anio').value.toLowerCase();
        const filas = document.querySelectorAll('#tabla-anual tbody tr');
        filas.forEach(fila => {{
            const texto = fila.textContent.toLowerCase();
            fila.style.display = texto.includes(filtro) ? '' : 'none';
        }});
    }}

    function descargarCSV() {{
        let csv = 'Fecha,Valor_CLP,Var_Acum_Pct\n';
        for (let i = 0; i < DATA.fechas_diarias.length; i++) {{
            csv += `${{DATA.fechas_diarias[i]}},${{DATA.valores_diarios[i]}},${{DATA.var_acum[i]}}\n`;
        }}
        const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'dolar_sii_diario.csv';
        a.click();
        URL.revokeObjectURL(url);
    }}
</script>
</body>
</html>
"""
    with open(archivo_html, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Reporte web interactivo generado: {archivo_html}")


def main():
    df_diario = obtener_serie_historica(anio_inicio=2000)
    df_anual = construir_analisis_anual(df_diario)
    resumen = construir_resumen_ejecutivo(df_diario, df_anual)

    print("\n=== RESUMEN EJECUTIVO ===")
    for k, v in resumen:
        print(f"- {k}: {v}")

    exportar_a_libreoffice(df_diario, df_anual, resumen, "dolar_sii_libreoffice.xlsx")
    exportar_reporte_web_interactivo(df_diario, df_anual, resumen, "reporte_dolar_sii_interactivo.html")


if __name__ == "__main__":
    main()
