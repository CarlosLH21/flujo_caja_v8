"""
App Streamlit - Construcción del Flujo de Caja de Proyectos
Evaluación Privada de Proyectos
"""

import streamlit as st
import pandas as pd
import io
import json
from calculos import (
    calcular_depreciacion, calcular_capital_trabajo,
    calcular_ir_fce, calcular_escudo_tributario,
    calcular_ffn, calcular_pyg, calcular_van, calcular_tir,
    calcular_modulo_igv
)

# ─────────────────────────────────────────────
st.set_page_config(page_title="Flujo de Caja", layout="wide")
st.title("📊 Constructor de Flujo de Caja")
st.caption("Evaluación Privada de Proyectos — Motor automático")

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Configuración del proyecto")
    nombre_proyecto  = st.text_input("Nombre del proyecto", "Mi Proyecto")
    periodos         = st.number_input("Vida útil (años)", min_value=1, max_value=20, value=4)
    tasa_ir          = st.number_input("Impuesto a la renta (%)", value=30.0) / 100
    tasa_descuento   = st.number_input("Tasa de descuento / COK (%)", value=10.0) / 100

    st.divider()
    st.subheader("Opciones del modelo")
    hay_igv           = st.toggle("¿Hay IGV?",                    value=False)
    hay_financiamiento= st.toggle("¿Hay financiamiento / deuda?", value=False)
    hay_inflacion     = st.toggle("¿Hay inflación?",              value=False)
    hay_credito_ventas= st.toggle("¿Ventas al crédito (CC)?",     value=False)
    permite_perdidas  = st.toggle("¿Se acumulan pérdidas tributarias?", value=True)

    tasa_igv   = st.number_input("Tasa IGV (%)",        value=19.0) / 100 if hay_igv   else 0.0
    inflacion  = st.number_input("Inflación anual (%)", value=40.0) / 100 if hay_inflacion else 0.0

    # ── GUARDAR / CARGAR ─────────────────────────────────────────
    st.divider()
    st.subheader("💾 Guardar / Cargar")

    archivo_cargado = st.file_uploader("📂 Cargar configuración (.json)", type=["json"])
    if archivo_cargado is not None:
        try:
            datos = json.load(archivo_cargado)
            for k, v in datos.items():
                if not k.startswith("_meta"):
                    st.session_state[k] = v
            st.success("✅ Cargado. Recarga la página para ver los datos.")
        except Exception as e:
            st.error(f"Error: {e}")

    if st.button("💾 Guardar configuración"):
        prefijos = ("prod_", "act_", "cost_", "cc_")
        config = {
            "_meta_periodos": int(periodos),
            "_meta_tasa_ir": float(tasa_ir * 100),
            "_meta_tasa_descuento": float(tasa_descuento * 100),
        }
        for k, v in st.session_state.items():
            if any(k.startswith(p) for p in prefijos) and isinstance(v, (int, float, str, bool)):
                config[k] = v
        buf_j = io.BytesIO(json.dumps(config, ensure_ascii=False, indent=2).encode())
        st.download_button("⬇️ Descargar .json", data=buf_j,
                           file_name=f"{nombre_proyecto.replace(' ','_')}_config.json",
                           mime="application/json", key="dl_config")

n = int(periodos)
etiquetas_periodos = [str(i) for i in range(1, n + 1)]

# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
tab1, tab2, tab_igv, tab3, tab5, tab4 = st.tabs([
    "💰 Ingresos", "🏗️ Inversión & Costos", "🧾 IGV",
    "🏦 Financiamiento", "📋 PyG", "📈 Resultados"
])

# ══════════════════════════════════════════════
# TAB 1 — INGRESOS
# ══════════════════════════════════════════════
with tab1:
    st.subheader("Módulo de Ingresos")
    num_productos = st.number_input("Nº de productos/servicios", min_value=1, max_value=10, value=1)

    ingresos_sin_igv = [0.0] * n
    ingresos_con_igv = [0.0] * n

    for i in range(int(num_productos)):
        with st.expander(f"Producto {i+1}", expanded=True):
            col1, col2 = st.columns(2)
            with col1:
                precio = st.number_input("Precio unitario (sin IGV)", key=f"prod_precio_{i}", value=0.0)
            with col2:
                tiene_igv_prod = st.checkbox("¿Grava IGV?", key=f"prod_igv_{i}", value=hay_igv)
            st.markdown("**Cantidades por período:**")
            cols = st.columns(n)
            for t in range(n):
                with cols[t]:
                    q = st.number_input(f"Per. {t+1}", key=f"prod_cant_{i}_{t}", value=0.0, min_value=0.0)
                    factor_inf = (1 + inflacion) ** (t + 1) if inflacion > 0 else 1.0
                    ing_t = precio * factor_inf * q
                    ingresos_sin_igv[t] += ing_t
                    ingresos_con_igv[t] += ing_t * (1 + tasa_igv) if (tiene_igv_prod and hay_igv) else ing_t

    if hay_credito_ventas:
        st.subheader("Cuentas por cobrar")
        cols = st.columns(n)
        cc = []
        for t in range(n):
            with cols[t]:
                cc.append(st.number_input(f"CC Per. {t+1}", key=f"cc_{t}", value=0.0, min_value=0.0))
        ingresos_sin_igv_efectivos = [ingresos_sin_igv[t] + (cc[t-1] if t > 0 else 0.0) for t in range(n)]
        ingresos_pyg = [ingresos_sin_igv[t] + cc[t] for t in range(n)]
    else:
        ingresos_sin_igv_efectivos = ingresos_sin_igv[:]
        ingresos_pyg = ingresos_sin_igv[:]

    st.dataframe(pd.DataFrame({
        "Período": etiquetas_periodos,
        "Ingresos (sin IGV)": [f"{x:,.2f}" for x in ingresos_sin_igv_efectivos],
        "Ingresos (con IGV)": [f"{x:,.2f}" for x in ingresos_con_igv],
    }), use_container_width=True)

# ══════════════════════════════════════════════
# TAB 2 — INVERSIÓN & COSTOS
# (todos los widgets y cálculos de inversión/costos/KL aquí)
# ══════════════════════════════════════════════
with tab2:
    st.subheader("Inversión inicial y activos")
    num_activos = st.number_input("Nº de activos", min_value=0, max_value=20, value=2)

    activos = []
    inv_sin_igv_p0 = 0.0
    inv_con_igv_p0 = 0.0
    inv_adicional  = {t: 0.0 for t in range(n)}
    liq_sin_igv    = 0.0
    liq_con_igv    = 0.0

    for i in range(int(num_activos)):
        with st.expander(f"Activo {i+1}", expanded=True):
            c1, c2, c3 = st.columns(3)
            with c1:
                nombre_act    = st.text_input("Nombre", key=f"act_nom_{i}", value=f"Activo {i+1}")
                valor_adq     = st.number_input("Valor adquisición (sin IGV)", key=f"act_val_{i}", value=0.0,
                                                help="Salida real de caja. Usar 0 si el activo es cedido sin desembolso.")
                valor_dep_base= st.number_input("Valor base para depreciación", key=f"act_valdep_{i}", value=valor_adq,
                                                help="Usar el valor de tasación si el activo fue cedido (ej: camión del tío).")
                periodo_compra= st.number_input("Período de compra (0=inicial)", key=f"act_per_{i}", value=0, min_value=0, max_value=n)
            with c2:
                deprecia       = st.checkbox("¿Deprecia?",          key=f"act_dep_{i}", value=True)
                vida_util      = st.number_input("Vida útil (años)", key=f"act_vu_{i}",  value=n, min_value=1) if deprecia else n
                val_res_contable = st.number_input("Valor residual contable", key=f"act_vrc_{i}", value=0.0) if deprecia else 0.0
            with c3:
                tiene_igv_act = st.checkbox("¿Compra grava IGV?",        key=f"act_igv_{i}",    value=False)
                se_vende_liq  = st.checkbox("¿Se vende en liquidación?", key=f"act_liq_{i}",    value=False)
                usar_val_libros = False
                val_venta_liq   = 0.0
                igv_venta_liq   = False
                if se_vende_liq:
                    usar_val_libros = st.checkbox("¿Valor libros en liq.?",   key=f"act_vl_{i}",     value=deprecia)
                    if not usar_val_libros:
                        val_venta_liq = st.number_input("Valor venta liq. (sin IGV)", key=f"act_vliq_{i}", value=0.0)
                    igv_venta_liq = st.checkbox("¿Venta liq. grava IGV?", key=f"act_igvliq_{i}", value=False)

            # Acumular inversión
            if int(periodo_compra) == 0:
                inv_sin_igv_p0 += valor_adq
                inv_con_igv_p0 += valor_adq * (1 + tasa_igv) if tiene_igv_act else valor_adq
            else:
                t_c = int(periodo_compra) - 1
                inv_adicional[t_c] = inv_adicional.get(t_c, 0.0) + valor_adq

            # Valor en libros para liquidación
            v_liq_final = 0.0
            if se_vende_liq:
                if deprecia and usar_val_libros:
                    dep_a = (valor_dep_base - val_res_contable) / vida_util
                    v_liq_final = max(valor_dep_base - dep_a * n, 0.0)
                else:
                    v_liq_final = val_venta_liq
                liq_sin_igv += v_liq_final
                liq_con_igv += v_liq_final * (1 + tasa_igv) if igv_venta_liq else v_liq_final

            activos.append({
                "nombre": nombre_act, "valor": valor_adq, "valor_dep": valor_dep_base,
                "periodo_compra": int(periodo_compra), "deprecia": deprecia,
                "vida_util": int(vida_util), "valor_residual_contable": val_res_contable,
                "tiene_igv": tiene_igv_act,
            })

    dep_por_periodo = calcular_depreciacion(activos, n)

    # Capital de trabajo
    st.subheader("Capital de trabajo")
    col_kt1, col_kt2 = st.columns(2)
    with col_kt1:
        pct_kt = st.number_input("% sobre incremento de ventas", value=10.0) / 100
    with col_kt2:
        base_kt = st.selectbox("Base para KT", ["Ventas sin IGV", "Ventas con IGV"])
    base_ventas_kt = ingresos_sin_igv if base_kt == "Ventas sin IGV" else ingresos_con_igv
    cambios_kl_lista, kl_recuperado = calcular_capital_trabajo(n, base_ventas_kt, pct_kt)

    # Costos operativos
    st.subheader("Costos operativos")
    num_costos = st.number_input("Nº de partidas de costo", min_value=1, max_value=15, value=3)
    costos_sin_igv = [0.0] * n
    costos_con_igv = [0.0] * n

    for i in range(int(num_costos)):
        with st.expander(f"Costo {i+1}", expanded=i < 3):
            c1, c2 = st.columns([2, 1])
            with c1:
                st.text_input("Nombre", key=f"cost_nom_{i}", value=f"Costo {i+1}")
            with c2:
                igv_costo = st.checkbox("¿Grava IGV?", key=f"cost_igv_{i}", value=False)
            cols_c = st.columns(n)
            for t in range(n):
                with cols_c[t]:
                    val_c = st.number_input(f"Per. {t+1}", key=f"cost_val_{i}_{t}", value=0.0)
                    costos_sin_igv[t] -= abs(val_c)
                    costos_con_igv[t] -= abs(val_c) * (1 + tasa_igv) if (igv_costo and hay_igv) else abs(val_c)

    # ── TABLA FORMATO OFICIAL ─────────────────────────────────────
    st.divider()
    st.subheader("📊 Módulo de Costos, Inversión y Liquidación")

    col_headers = ["Concepto", "0"] + [str(t+1) for t in range(n)] + ["Liq."]

    def fmt_val(v):
        if isinstance(v, str):
            return v
        return f"{v:,.0f}" if abs(v) > 0.001 else ""

    def fila(concepto, vals):
        return [concepto] + [fmt_val(v) for v in vals]

    kl_año0 = cambios_kl_lista[0]
    kl_liq  = kl_recuperado
    nombre_activo_liq = next((a["nombre"] for a in activos if liq_sin_igv > 0), "Activo")

    # BLOQUE SIN IGV
    rows = []
    rows.append(fila("COSTOS SIN IGV",          [""] * (n+2)))
    rows.append(fila("H. Inversión y liquidación",
        [-inv_sin_igv_p0 + kl_año0] + [0.0]*n + [liq_sin_igv + kl_liq]))
    rows.append(fila(f"  {nombre_activo_liq}",
        [-inv_sin_igv_p0]            + [0.0]*n + [liq_sin_igv]))
    rows.append(fila("  Cambio en KL",
        [kl_año0]                    + [0.0]*n + [kl_liq]))
    rows.append(fila("I. Costos",
        [0.0] + costos_sin_igv + [0.0]))
    for i in range(int(num_costos)):
        nom = st.session_state.get(f"cost_nom_{i}", f"Costo {i+1}")
        vc  = [-abs(st.session_state.get(f"cost_val_{i}_{t}", 0.0)) for t in range(n)]
        rows.append(fila(f"  {nom}", [0.0] + vc + [0.0]))
    rows.append(fila("N. Total sin IGV (H+I)",
        [-inv_sin_igv_p0 + kl_año0] + costos_sin_igv + [liq_sin_igv + kl_liq]))

    # SEPARADOR
    rows.append([""] * len(col_headers))

    # BLOQUE CON IGV
    rows.append(fila("COSTOS CON IGV",              [""] * (n+2)))
    rows.append(fila("O. Inversión y liquidación (×1.19)",
        [-inv_con_igv_p0 + kl_año0] + [0.0]*n + [liq_con_igv + kl_liq]))
    rows.append(fila(f"  {nombre_activo_liq}",
        [-inv_con_igv_p0]            + [0.0]*n + [liq_con_igv]))
    rows.append(fila("  Cambio en KL",
        [kl_año0]                    + [0.0]*n + [kl_liq]))
    rows.append(fila("P. Costos",
        [0.0] + costos_con_igv + [0.0]))
    for i in range(int(num_costos)):
        nom   = st.session_state.get(f"cost_nom_{i}", f"Costo {i+1}")
        igv_c = st.session_state.get(f"cost_igv_{i}", False)
        vc    = [abs(st.session_state.get(f"cost_val_{i}_{t}", 0.0)) for t in range(n)]
        vc_con = [-v * (1 + tasa_igv) if (igv_c and hay_igv) else -v for v in vc]
        rows.append(fila(f"  {nom}", [0.0] + vc_con + [0.0]))
    rows.append(fila("U. Total con IGV (O+P)",
        [-inv_con_igv_p0 + kl_año0] + costos_con_igv + [liq_con_igv + kl_liq]))

    df_mod2 = pd.DataFrame(rows, columns=col_headers)
    st.dataframe(df_mod2, use_container_width=True, hide_index=True)

    try:
        buf_xl = io.BytesIO()
        with pd.ExcelWriter(buf_xl, engine="openpyxl") as writer:
            df_mod2.to_excel(writer, sheet_name="Módulo 2", index=False)
        buf_xl.seek(0)
        st.download_button("⬇️ Descargar Módulo 2 en Excel", data=buf_xl,
                           file_name="modulo2_inversion_costos.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except ImportError:
        st.warning("Agrega openpyxl>=3.1.0 al requirements.txt para exportar a Excel.")

# ══════════════════════════════════════════════
# TAB IGV — MÓDULO DE IGV
# ══════════════════════════════════════════════
with tab_igv:
    if hay_igv:
        st.subheader("3. Módulo de IGV")
        pago_igv, igv_detalle = calcular_modulo_igv(
            n, ingresos_sin_igv_efectivos, ingresos_con_igv,
            costos_sin_igv, costos_con_igv,
            inv_sin_igv_p0, inv_con_igv_p0,
            liq_sin_igv, liq_con_igv, tasa_igv
        )
        col_igv = ["Concepto", "0"] + [str(t+1) for t in range(n)] + ["Liq."]
        V = igv_detalle["V"]
        W = igv_detalle["W"]
        X = igv_detalle["X"]
        Y = igv_detalle["Y"]
        Z = igv_detalle["Z"]

        def fv(v):
            return f"{v:,.0f}" if abs(v) > 0.001 else ""

        rows_igv = [
            ["V. IGV ingresos (débito fiscal)"]  + [fv(v) for v in V],
            ["W. IGV egresos (crédito fiscal)"]  + [fv(v) for v in W],
            ["X. Diferencia"]                    + [fv(v) for v in X],
            ["Y. Crédito tributario acumulado"]  + [fv(v) for v in Y],
            ["Z. Pago de IGV"]                   + [fv(v) for v in Z],
        ]
        st.dataframe(pd.DataFrame(rows_igv, columns=col_igv),
                     use_container_width=True, hide_index=True)
        st.caption("V = débito fiscal (IGV cobrado). W = crédito fiscal (IGV pagado en compras). "
                   "X = V + W. Y = crédito acumulado cuando X > 0. Z = pago efectivo al fisco.")
    else:
        pago_igv    = [0.0] * (n + 2)
        igv_detalle = None
        st.info("El IGV no está activado en este proyecto. Actívalo desde el sidebar.")

# ══════════════════════════════════════════════
# TAB 3 — FINANCIAMIENTO
# ══════════════════════════════════════════════
with tab3:
    if hay_financiamiento:
        st.subheader("Módulo de Financiamiento Neto")
        c1, c2, c3 = st.columns(3)
        with c1: prestamo         = st.number_input("Monto del préstamo",        value=0.0, min_value=0.0)
        with c2: tasa_prestamo    = st.number_input("Tasa de interés anual (%)", value=12.0) / 100
        with c3: periodos_prestamo= st.number_input("Períodos de amortización",  value=n, min_value=1, max_value=n)

        ffn_data = calcular_ffn(prestamo, tasa_prestamo, int(periodos_prestamo), tasa_ir, inflacion)

        # ── Tabla transpuesta estilo libro de texto ───────────────
        def fmt_ffn(v, vacio_si_cero=True):
            if vacio_si_cero and abs(v) < 0.005:
                return ""
            return f"{v:,.0f}"

        per_cols = [""] + ["0"] + [str(t+1) for t in range(n)]

        # Construir valores por fila: [concepto, per0, per1, …, pern]
        amort  = ffn_data["amortizacion"]
        int_n  = ffn_data["intereses_nominales"]
        esc_n  = ffn_data["escudo_nominal"]
        ffn_r  = ffn_data["ffn_real"]

        filas_ffn = [
            ["AA. Principal"]             + [fmt_ffn(prestamo, False)] + [""] * n,
            ["AB. Amortización"]          + [""] + [fmt_ffn(-abs(v)) for v in amort],
            ["AC. Intereses"]             + [""] + [fmt_ffn(-abs(v)) for v in int_n],
            ["AD. Escudo tributario"]     + [""] + [fmt_ffn(v)       for v in esc_n],
            ["**AE. Financiamiento neto**"] + [fmt_ffn(ffn_r[t], False) for t in range(n+1)],
        ]

        df_ffn = pd.DataFrame(filas_ffn, columns=per_cols)

        def estilo_ffn(df):
            styles = pd.DataFrame("", index=df.index, columns=df.columns)
            styles.iloc[4, :] = "font-weight: bold"
            return styles

        st.dataframe(
            df_ffn.style.apply(estilo_ffn, axis=None),
            use_container_width=True,
            hide_index=True,
        )

        # ── Notas al pie ──────────────────────────────────────────
        st.divider()
        per_amort = int(periodos_prestamo)
        st.caption(f"(B) AB = {prestamo:,.0f} / {per_amort}.")
        st.caption(f"(C) AC = -{tasa_prestamo:.0%} × Remanente deuda.")
        st.caption(f"(D) AD = -{int(tasa_ir*100)/100:.1f} × AC.")
        st.caption("(E) AE = AA + AB + AC + AD.")
        intereses_reales = ffn_data["intereses_reales"]
        escudo_real      = ffn_data["escudo_real"]
        ffn_real         = ffn_data["ffn_real"]
    else:
        prestamo          = 0.0
        intereses_reales  = [0.0] * n
        escudo_real       = [0.0] * n
        ffn_real          = [0.0] * (n + 1)
        st.info("No hay financiamiento externo en este proyecto.")

# ══════════════════════════════════════════════
# TAB 4 — RESULTADOS
# ══════════════════════════════════════════════
with tab4:
    st.subheader("6. Flujo de Caja")

    ir_fce, base_imponible = calcular_ir_fce(
        n, ingresos_sin_igv_efectivos, costos_sin_igv,
        dep_por_periodo, tasa_ir, permite_perdidas
    )

    # ── Cálculo de vectores FCE / FCF ────────────────────────────
    fce_p0 = -inv_con_igv_p0 + cambios_kl_lista[0] + (pago_igv[0] if hay_igv else 0.0)
    fce_periodos = []
    for t in range(n):
        kl_t       = cambios_kl_lista[t + 1] if t + 1 < len(cambios_kl_lista) else 0.0
        inv_adic_t = -inv_adicional.get(t, 0.0)
        if hay_igv:
            fce_t = ingresos_con_igv[t] + costos_con_igv[t] + ir_fce[t] + kl_t + pago_igv[t+1] + inv_adic_t
        else:
            fce_t = ingresos_sin_igv_efectivos[t] + costos_sin_igv[t] + ir_fce[t] + kl_t + inv_adic_t
        fce_periodos.append(fce_t)

    igv_liq   = pago_igv[-1] if hay_igv else 0.0
    fce_liq   = (liq_con_igv if hay_igv else liq_sin_igv) + kl_recuperado + igv_liq
    fce_total = [fce_p0] + fce_periodos + [fce_liq]
    fcf_total = [fce_total[t] + (ffn_real[t] if t < len(ffn_real) else 0.0)
                 for t in range(len(fce_total))]

    # ── Vectores por fila (largo = n+2: per0 + per1..n + liq) ────
    # Ingresos: solo períodos 1..n (per0 y liq vacíos)
    ing_fc   = [ingresos_con_igv[t] if hay_igv else ingresos_sin_igv_efectivos[t] for t in range(n)]
    # Inversión + liq: per0 y liq tienen valor, períodos operativos vacíos
    inv_fc_0 = -(inv_con_igv_p0 if hay_igv else inv_sin_igv_p0)
    liq_fc   =  (liq_con_igv   if hay_igv else liq_sin_igv)
    # KL: per0 y liq tienen valor, períodos operativos vacíos
    kl_0     = cambios_kl_lista[0]
    # Costos operativos: solo períodos 1..n
    cos_fc   = [costos_con_igv[t] if hay_igv else costos_sin_igv[t] for t in range(n)]
    # IGV: período 0, 1..n y liq
    igv_fc_0 = pago_igv[0] if hay_igv else 0.0
    igv_fc_n = [pago_igv[t+1] if hay_igv else 0.0 for t in range(n)]
    igv_fc_l = igv_liq
    # IR: solo períodos 1..n
    ir_fc    = ir_fce
    # FFN: per0..n (sin liq)
    ffn_vals = [ffn_real[t] if t < len(ffn_real) else 0.0 for t in range(n+1)]

    def fv(v):
        return f"{v:,.0f}" if abs(v) > 0.005 else ""

    # Columnas: "" | 0 | 1 | 2 | … | n | Liq.
    cols_fc = ["", "0"] + [str(t+1) for t in range(n)] + ["Liq."]

    filas_fc = [
        ["AM. FC ingresos"]
            + [""] + [fv(v) for v in ing_fc] + [""],
        ["AN. FC de inversión y Liq."]
            + [fv(inv_fc_0)] + [""] * n + [fv(liq_fc)],
        ["AO. Cambio en KL"]
            + [fv(kl_0)] + [""] * n + [fv(kl_recuperado)],
        ["AP. FC costos"]
            + [""] + [fv(v) for v in cos_fc] + [""],
    ]
    if hay_igv:
        filas_fc.append(
            ["AQ. Pago de IGV"]
            + [fv(igv_fc_0)] + [fv(v) for v in igv_fc_n] + [fv(igv_fc_l)]
        )
    filas_fc += [
        ["AR. Impuesto a la renta"]
            + [""] + [fv(v) for v in ir_fc] + [""],
        ["**AS. Flujo de caja económico**"]
            + [fv(v) for v in fce_total],
        ["**AT. FC financiamiento neto**"]
            + [fv(ffn_vals[t]) for t in range(n+1)] + [""],
        ["**AU. Flujo de caja financiero**"]
            + [fv(v) for v in fcf_total],
    ]

    df_fc = pd.DataFrame(filas_fc, columns=cols_fc)

    bold_rows = {len(filas_fc)-3, len(filas_fc)-2, len(filas_fc)-1}

    def estilo_fc(df):
        styles = pd.DataFrame("", index=df.index, columns=df.columns)
        for idx in bold_rows:
            styles.iloc[idx, :] = "font-weight: bold"
        return styles

    st.dataframe(
        df_fc.style.apply(estilo_fc, axis=None),
        use_container_width=True,
        hide_index=True,
    )

    # ── Notas al pie ──────────────────────────────────────────────
    st.divider()
    etiqueta_ing = "G" if hay_igv else "F"
    etiqueta_cos = "P" if hay_igv else "I"
    st.caption(f"(M) AM = {etiqueta_ing}.   *(FC ingresos con IGV si aplica)*")
    st.caption("(N) AN = O.   *(FC inversión y liquidación con IGV si aplica)*")
    st.caption("(O) AO = Cambio en capital de trabajo.")
    st.caption(f"(P) AP = {etiqueta_cos}.   *(FC costos con IGV si aplica)*")
    if hay_igv:
        st.caption("(Q) AQ = Z.   *(Pago neto de IGV al fisco)*")
    st.caption(f"(R) AR = AK − AD.   *(IR del FCE = IR PyG − escudo tributario)*")
    st.caption("(S) AS = AM + AN + AO + AP" + (" + AQ" if hay_igv else "") + " + AR.")
    st.caption("(T) AT = AE.   *(Financiamiento neto del módulo 4)*")
    st.caption("(U) AU = AS + AT.")

    # ── Indicadores VAN / TIR ─────────────────────────────────────
    st.divider()
    st.subheader("📌 Indicadores")
    van_fce = calcular_van(fce_total, tasa_descuento)
    van_fcf = calcular_van(fcf_total, tasa_descuento)
    try:    tir_fce = calcular_tir(fce_total) * 100
    except: tir_fce = float("nan")
    try:    tir_fcf = calcular_tir(fcf_total) * 100
    except: tir_fcf = float("nan")

    col_v1, col_v2, col_v3, col_v4 = st.columns(4)
    with col_v1: st.metric("VAN (FCE)", f"{van_fce:,.2f}")
    with col_v2: st.metric("TIR (FCE)", f"{tir_fce:.2f}%")
    with col_v3: st.metric("VAN (FCF)", f"{van_fcf:,.2f}")
    with col_v4: st.metric("TIR (FCF)", f"{tir_fcf:.2f}%")

# ══════════════════════════════════════════════
# TAB 5 — PyG  (va entre Financiamiento y Resultados)
# ══════════════════════════════════════════════
with tab5:
    st.subheader("5. Estado de Pérdidas y Ganancias")

    pyg = calcular_pyg(n, ingresos_pyg, costos_sin_igv, dep_por_periodo,
                       intereses_reales, tasa_ir, permite_perdidas)

    # ── Etiquetas de referencia ───────────────────────────────────
    # Las letras de referencia siguen la convención del libro (AF, AG, …)
    ref_ing   = "AF"
    ref_cos   = "AG"
    ref_dep   = "AH"
    ref_int   = "AI"
    ref_ub    = "AJ"
    ref_ir    = "AK"
    ref_un    = "AL"

    def fmt_pyg(v):
        """Formatea número: positivos sin signo, negativos con signo."""
        if abs(v) < 0.005:
            return ""
        return f"{v:,.0f}"

    # ── Construcción de la tabla transpuesta ─────────────────────
    # Columnas: Concepto | 1 | 2 | … | n
    cols_pyg = [""] + [str(r["periodo"]) for r in pyg]

    filas_pyg = [
        [f"{ref_ing}. Ingresos"]            + [fmt_pyg(r["ventas"])            for r in pyg],
        [f"{ref_cos}. Costos de operación"] + [fmt_pyg(r["costos_operativos"]) for r in pyg],
        [f"{ref_dep}. Depreciación"]        + [fmt_pyg(r["depreciacion"])       for r in pyg],
        [f"{ref_int}. Intereses"]           + [fmt_pyg(r["intereses"])          for r in pyg],
        [f"**{ref_ub}. Utilidad bruta**"]   + [fmt_pyg(r["utilidad_bruta"])     for r in pyg],
        [f"**{ref_ir}. Impuesto a la renta ({int(tasa_ir*100)}%)**"]
                                            + [fmt_pyg(r["ir"])                 for r in pyg],
        [f"**{ref_un}. Utilidad neta**"]    + [fmt_pyg(r["utilidad_neta"])      for r in pyg],
    ]

    df_pyg = pd.DataFrame(filas_pyg, columns=cols_pyg)

    # Estilo: negrita en filas de totales
    def estilo_pyg(df):
        bold_rows = {4, 5, 6}   # índices 0-based de AJ, AK, AL
        styles = pd.DataFrame("", index=df.index, columns=df.columns)
        for idx in bold_rows:
            styles.iloc[idx, :] = "font-weight: bold"
        return styles

    st.dataframe(
        df_pyg.style.apply(estilo_pyg, axis=None),
        use_container_width=True,
        hide_index=True,
    )

    # ── Notas al pie (estilo libro de texto) ─────────────────────
    st.divider()

    # Detectar fórmula de depreciación del primer activo que deprecia
    act_dep = next((a for a in activos if a.get("deprecia", False)), None)
    if act_dep:
        v_dep  = act_dep["valor_dep"]
        vrc    = act_dep["valor_residual_contable"]
        vu     = act_dep["vida_util"]
        dep_anual = (v_dep - vrc) / vu
        nota_dep = (
            f"({ref_dep[1]}) {ref_dep} = "
            f"({v_dep:,.0f} - {vrc:,.0f}) / {vu} = {dep_anual:,.0f}."
        )
    else:
        nota_dep = f"({ref_dep[1]}) {ref_dep} = depreciación lineal de los activos."

    notas = [
        f"({ref_ing[1]}) {ref_ing} = F.   *(Ingresos del módulo de ingresos)*",
        f"({ref_cos[1]}) {ref_cos} = I.   *(Costos operativos sin IGV)*",
        nota_dep,
        f"({ref_int[1]}) {ref_int} = AC.  *(Intereses del módulo de financiamiento)*",
        f"({ref_ub[1]}) {ref_ub} = {ref_ing} + {ref_cos} + {ref_dep} + {ref_int}.",
        f"({ref_ir[1]}) {ref_ir} = -{int(tasa_ir*100)/100} × {ref_ub}.",
        f"({ref_un[1]}) {ref_un} = {ref_ub} + {ref_ir}.",
    ]
    for nota in notas:
        st.caption(nota)

    st.info("💡 El IR del PyG difiere del IR del FCE cuando hay financiamiento (escudo tributario).")
