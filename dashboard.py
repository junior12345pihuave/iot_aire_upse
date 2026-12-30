
import os
from io import BytesIO

import streamlit as st
import pandas as pd
import plotly.express as px

from dotenv import load_dotenv
from supabase import create_client
from streamlit_autorefresh import st_autorefresh

from analizar_eventos_dashboard import obtener_eventos


# ==========================================
# CONFIGURACION GENERAL
# ==========================================

st.set_page_config(
    page_title="Monitoreo de Calidad del Aire - UPSE",
    page_icon="🌡️",
    layout="wide"
)

# Actualizacion automatica cada 30 segundos
st_autorefresh(
    interval=30_000,
    key="actualizacion_automatica"
)

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


st.title("Sistema IoT de Monitoreo de Calidad del Aire")
st.subheader("Laboratorio de Química - UPSE")

st.caption(
    "Visualización de las mediciones ambientales "
    "almacenadas mediante el sistema IoT."
)

st.caption("Actualización automática cada 30 segundos.")


# ==========================================
# CONEXION CON SUPABASE
# ==========================================

@st.cache_resource
def conectar_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)


# ==========================================
# CONSULTA PAGINADA DE MEDICIONES
# ==========================================

@st.cache_data(ttl=30)
def obtener_mediciones():

    cliente = conectar_supabase()

    registros = []
    inicio = 0
    tamano_pagina = 1000

    while True:

        respuesta = (
            cliente.table("mediciones_aire")
            .select("*")
            .order("fecha_registro", desc=False)
            .range(inicio, inicio + tamano_pagina - 1)
            .execute()
        )

        pagina = respuesta.data
        registros.extend(pagina)

        if len(pagina) < tamano_pagina:
            break

        inicio += tamano_pagina

    return pd.DataFrame(registros)


# ==========================================
# GENERAR ARCHIVO EXCEL
# ==========================================

def generar_excel(datos, eventos_por_modelo):

    # ======================================
    # HOJA 1: MEDICIONES
    # ======================================

    columnas = [
        "fecha",
        "hora",
        "temperatura",
        "humedad",
        "tvoc",
        "eco2",
        "aqi",
        "sht31_valido",
        "ens160_valido",
        "fecha_registro"
    ]

    mediciones = datos[columnas].copy()

    mediciones = mediciones.rename(columns={
        "fecha": "Fecha",
        "hora": "Hora",
        "temperatura": "Temperatura (°C)",
        "humedad": "Humedad relativa (%)",
        "tvoc": "TVOC (ppb)",
        "eco2": "eCO2 (ppm)",
        "aqi": "AQI",
        "sht31_valido": "SHT31 válido",
        "ens160_valido": "ENS160 válido",
        "fecha_registro": "Fecha de registro"
    })

    mediciones["Fecha de registro"] = (
        mediciones["Fecha de registro"].astype(str)
    )

    # ======================================
    # HOJA 2: EVENTOS DETECTADOS
    # ======================================

    columnas_eventos = [
        "fecha",
        "hora",
        "temperatura",
        "humedad",
        "tvoc",
        "eco2",
        "variable_mayor_desviacion",
        "magnitud_desviacion",
        "modelo"
    ]

    lista_eventos = []

    for nombre_modelo, eventos in eventos_por_modelo.items():

        if not eventos.empty:

            lista_eventos.append(
                eventos[columnas_eventos].copy()
            )

    if lista_eventos:

        eventos_exportar = pd.concat(
            lista_eventos,
            ignore_index=True
        )

    else:

        eventos_exportar = pd.DataFrame(
            columns=columnas_eventos
        )

    eventos_exportar = eventos_exportar.rename(columns={
        "fecha": "Fecha",
        "hora": "Hora",
        "temperatura": "Temperatura (°C)",
        "humedad": "Humedad relativa (%)",
        "tvoc": "TVOC (ppb)",
        "eco2": "eCO2 (ppm)",
        "variable_mayor_desviacion": "Variable con mayor desviación",
        "magnitud_desviacion": "Magnitud (desviaciones estándar)",
        "modelo": "Modelo"
    })

    if not eventos_exportar.empty:

        eventos_exportar["Fecha"] = pd.to_datetime(
            eventos_exportar["Fecha"],
            errors="coerce"
        ).dt.strftime("%d/%m/%Y")

    # ======================================
    # CREAR ARCHIVO EXCEL
    # ======================================

    archivo = BytesIO()

    with pd.ExcelWriter(
        archivo,
        engine="openpyxl"
    ) as escritor:

        mediciones.to_excel(
            escritor,
            index=False,
            sheet_name="Mediciones"
        )

        eventos_exportar.to_excel(
            escritor,
            index=False,
            sheet_name="Eventos detectados"
        )

    archivo.seek(0)

    return archivo.getvalue()


# ==========================================
# EJECUCION PRINCIPAL
# ==========================================

try:

    if not SUPABASE_URL or not SUPABASE_KEY:

        st.error(
            "No se encontraron las credenciales "
            "de Supabase en el archivo .env."
        )

        st.stop()

    df = obtener_mediciones()

    if df.empty:

        st.warning(
            "Todavía no existen mediciones almacenadas."
        )

        st.stop()


    # ======================================
    # PREPARACION DE LOS DATOS
    # ======================================

    df["fecha_registro"] = pd.to_datetime(
        df["fecha_registro"],
        errors="coerce",
        utc=True
    )

    df["fecha"] = pd.to_datetime(
        df["fecha"],
        errors="coerce"
    )

    columnas_numericas = [
        "temperatura",
        "humedad",
        "tvoc",
        "eco2",
        "aqi"
    ]

    for columna in columnas_numericas:

        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce"
        )

    df = df.dropna(
        subset=["fecha", "fecha_registro"]
    )

    df = df.sort_values("fecha_registro")

    if df.empty:

        st.warning(
            "No existen registros con fechas válidas."
        )

        st.stop()


    # ======================================
    # ESTADO DE LAS MEDICIONES
    # ======================================

    st.markdown("### Monitoreo de mediciones actuales")

    ultimo = df.iloc[-1]

    col1, col2, col3, col4, col5 = st.columns(5)

    col1.metric(
        "Temperatura",
        f"{ultimo['temperatura']:.2f} °C"
        if pd.notna(ultimo["temperatura"]) else "Sin dato"
    )

    col2.metric(
        "Humedad relativa",
        f"{ultimo['humedad']:.2f} %"
        if pd.notna(ultimo["humedad"]) else "Sin dato"
    )

    col3.metric(
        "TVOC",
        f"{ultimo['tvoc']:.0f} ppb"
        if pd.notna(ultimo["tvoc"]) else "Sin dato"
    )

    col4.metric(
        "eCO₂",
        f"{ultimo['eco2']:.0f} ppm"
        if pd.notna(ultimo["eco2"]) else "Sin dato"
    )

    col5.metric(
        "AQI",
        f"{ultimo['aqi']:.0f}"
        if pd.notna(ultimo["aqi"]) else "Sin dato"
    )

    st.caption(
        "Último registro almacenado: "
        + ultimo["fecha_registro"].strftime(
            "%d/%m/%Y %H:%M:%S UTC"
        )
    )

    st.caption(
        f"Total de mediciones almacenadas: {len(df)}"
    )

    st.divider()


    # ======================================
    # FILTRO POR FECHAS
    # ======================================

    st.markdown("### Consulta del historial")

    fecha_minima = df["fecha"].min().date()
    fecha_maxima = df["fecha"].max().date()

    rango_fechas = st.date_input(
        "Selecciona el período que deseas consultar:",
        value=(fecha_minima, fecha_maxima),
        min_value=fecha_minima,
        max_value=fecha_maxima,
        format="DD/MM/YYYY"
    )

    if not isinstance(rango_fechas, (tuple, list)) or len(rango_fechas) != 2:

        st.info(
            "Selecciona una fecha inicial y una fecha final."
        )

        st.stop()

    fecha_inicio, fecha_fin = rango_fechas

    df_filtrado = df[
        (df["fecha"].dt.date >= fecha_inicio) &
        (df["fecha"].dt.date <= fecha_fin)
    ].copy()

    if df_filtrado.empty:

        st.warning(
            "No existen mediciones en el período seleccionado."
        )

        st.stop()

    st.caption(
        f"Registros del período: {len(df_filtrado)} "
        f"de {len(df)} registros almacenados."
    )


    # ======================================
    # GRAFICAS HISTORICAS
    # ======================================

    st.markdown("### Evolución temporal de las mediciones")

    fig_temp = px.line(
        df_filtrado,
        x="fecha_registro",
        y="temperatura",
        title="Variación de temperatura",
        labels={
            "fecha_registro": "Fecha y hora",
            "temperatura": "Temperatura (°C)"
        }
    )

    st.plotly_chart(fig_temp, width="stretch")


    fig_humedad = px.line(
        df_filtrado,
        x="fecha_registro",
        y="humedad",
        title="Variación de humedad relativa",
        labels={
            "fecha_registro": "Fecha y hora",
            "humedad": "Humedad relativa (%)"
        }
    )

    st.plotly_chart(fig_humedad, width="stretch")


    col_a, col_b = st.columns(2)

    with col_a:

        fig_tvoc = px.line(
            df_filtrado,
            x="fecha_registro",
            y="tvoc",
            title="Variación de TVOC",
            labels={
                "fecha_registro": "Fecha y hora",
                "tvoc": "TVOC (ppb)"
            }
        )

        st.plotly_chart(fig_tvoc, width="stretch")


    with col_b:

        fig_eco2 = px.line(
            df_filtrado,
            x="fecha_registro",
            y="eco2",
            title="Variación de eCO₂",
            labels={
                "fecha_registro": "Fecha y hora",
                "eco2": "eCO₂ (ppm)"
            }
        )

        st.plotly_chart(fig_eco2, width="stretch")


    fig_aqi = px.line(
        df_filtrado,
        x="fecha_registro",
        y="aqi",
        title="Variación del índice AQI",
        labels={
            "fecha_registro": "Fecha y hora",
            "aqi": "AQI"
        }
    )

    st.plotly_chart(fig_aqi, width="stretch")


    # ======================================
    # DETECCION Y ANALISIS DE EVENTOS
    # ======================================

    st.divider()

    st.markdown("### Detección de comportamientos atípicos")

    st.caption(
        "Los siguientes resultados corresponden a la aplicación "
        "de los tres modelos sobre las mediciones del período "
        "seleccionado. La magnitud indica la desviación respecto "
        "a la referencia estadística de entrenamiento."
    )

    try:

        eventos_por_modelo = obtener_eventos(df_filtrado)

        nombres_modelos = [
            "Isolation Forest",
            "One-Class SVM",
            "LOF"
        ]

        cantidades = {
            nombre: len(eventos_por_modelo[nombre])
            for nombre in nombres_modelos
        }

        col_if, col_svm, col_lof = st.columns(3)

        col_if.metric(
            "Isolation Forest",
            cantidades["Isolation Forest"]
        )

        col_svm.metric(
            "One-Class SVM",
            cantidades["One-Class SVM"]
        )

        col_lof.metric(
            "Local Outlier Factor",
            cantidades["LOF"]
        )

        # Grafico comparativo de eventos
        df_comparacion = pd.DataFrame({
            "Modelo": list(cantidades.keys()),
            "Eventos identificados": list(cantidades.values())
        })

        fig_eventos = px.bar(
            df_comparacion,
            x="Modelo",
            y="Eventos identificados",
            title="Comparación de eventos identificados por modelo",
            text="Eventos identificados",
            labels={
                "Modelo": "Modelo de detección",
                "Eventos identificados": "Cantidad de eventos"
            }
        )

        fig_eventos.update_traces(
            textposition="outside"
        )

        st.plotly_chart(
            fig_eventos,
            width="stretch"
        )

        # Tablas individuales de eventos
        st.markdown("#### Detalle de eventos por modelo")

        tab_if, tab_svm, tab_lof = st.tabs([
            "Isolation Forest",
            "One-Class SVM",
            "LOF"
        ])

        columnas_eventos = [
            "fecha",
            "hora",
            "temperatura",
            "humedad",
            "tvoc",
            "eco2",
            "variable_mayor_desviacion",
            "magnitud_desviacion"
        ]

        nombres_columnas_eventos = {
            "fecha": "Fecha",
            "hora": "Hora",
            "temperatura": "Temperatura (°C)",
            "humedad": "Humedad relativa (%)",
            "tvoc": "TVOC (ppb)",
            "eco2": "eCO₂ (ppm)",
            "variable_mayor_desviacion": "Variable con mayor desviación",
            "magnitud_desviacion": "Magnitud (desviaciones estándar)"
        }

        def mostrar_eventos(nombre_modelo):

            datos_eventos = eventos_por_modelo[nombre_modelo]

            if datos_eventos.empty:

                st.info(
                    "El modelo no identificó eventos "
                    "en el período seleccionado."
                )

            else:

                tabla_eventos = datos_eventos[
                    columnas_eventos
                ].copy()

                tabla_eventos["fecha"] = pd.to_datetime(
                    tabla_eventos["fecha"],
                    errors="coerce"
                ).dt.strftime("%d/%m/%Y")

                tabla_eventos["hora"] = (
                    tabla_eventos["hora"].astype(str)
                )

                tabla_eventos = tabla_eventos.rename(
                    columns=nombres_columnas_eventos
                )

                st.dataframe(
                    tabla_eventos,
                    width="stretch",
                    hide_index=True
                )

        with tab_if:
            mostrar_eventos("Isolation Forest")

        with tab_svm:
            mostrar_eventos("One-Class SVM")

        with tab_lof:
            mostrar_eventos("LOF")

        st.caption(
            "Nota: los resultados actuales son preliminares. "
            "La evaluación definitiva de los modelos se realizará "
            "con los datos experimentales y las desviaciones "
            "controladas establecidas en la investigación."
        )

    except Exception as error_modelos:

        st.error(
            "No fue posible realizar el análisis de eventos. "
            "Verifica los archivos de modelos y el módulo "
            "analizar_eventos_dashboard.py."
        )

        st.exception(error_modelos)


    # ======================================
    # TABLA DE MEDICIONES
    # ======================================

    st.divider()

    st.markdown("### Historial de registros")

    columnas_mostrar = [
        "fecha",
        "hora",
        "temperatura",
        "humedad",
        "tvoc",
        "eco2",
        "aqi",
        "sht31_valido",
        "ens160_valido"
    ]

    tabla = df_filtrado.copy()

    tabla["fecha"] = tabla["fecha"].dt.strftime(
        "%d/%m/%Y"
    )

    st.dataframe(
        tabla.sort_values(
            "fecha_registro",
            ascending=False
        )[columnas_mostrar],
        width="stretch",
        hide_index=True
    )


    # ======================================
    # EXPORTACION DE MEDICIONES Y EVENTOS
    # ======================================

    st.divider()

    st.markdown("### Exportación de mediciones y eventos")

    st.write(
        "Descarga un archivo Excel con las mediciones ambientales "
        "y los eventos identificados por cada modelo en el período "
        "seleccionado."
    )

    archivo_excel = generar_excel(
        df_filtrado,
        eventos_por_modelo
    )

    st.download_button(
        label="Descargar mediciones y eventos en Excel",
        data=archivo_excel,
        file_name=(
            f"analisis_aire_{fecha_inicio}_{fecha_fin}.xlsx"
        ),
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        width="stretch"
    )

    st.caption(
        f"El archivo Excel contiene {len(df_filtrado)} mediciones "
        "y los eventos identificados por los tres modelos."
    )


except Exception as e:

    st.error(
        "No fue posible consultar o procesar "
        "las mediciones de Supabase."
    )

    st.exception(e)
