
import joblib
import pandas as pd
from pathlib import Path

# ==========================================
# CONFIGURACION
# ==========================================

CARPETA_MODELOS = Path("modelos_entrenados")
ARCHIVO_REFERENCIA = Path(
    "datos_procesados/dataset_preparado.csv"
)

VARIABLES = [
    "tvoc",
    "eco2",
    "temperatura",
    "humedad"
]

NOMBRES_VARIABLES = {
    "tvoc": "TVOC",
    "eco2": "eCO2",
    "temperatura": "Temperatura",
    "humedad": "Humedad relativa"
}

ARCHIVOS_MODELOS = {
    "Isolation Forest": "isolation_forest.joblib",
    "One-Class SVM": "one_class_svm.joblib",
    "LOF": "lof.joblib"
}


# ==========================================
# CARGAR MODELOS
# ==========================================

def cargar_modelos():

    modelos = {}

    for nombre, archivo in ARCHIVOS_MODELOS.items():

        ruta = CARPETA_MODELOS / archivo

        if not ruta.exists():
            raise FileNotFoundError(
                f"No se encontró el modelo: {ruta}"
            )

        modelos[nombre] = joblib.load(ruta)

    return modelos


# ==========================================
# CALCULAR REFERENCIA DE ENTRENAMIENTO
# ==========================================

def obtener_referencia():

    referencia = pd.read_csv(ARCHIVO_REFERENCIA)

    referencia = referencia[
        (referencia["sht31_valido"] == True) &
        (referencia["ens160_valido"] == True)
    ].copy()

    referencia = referencia.dropna(subset=VARIABLES)

    # Los primeros 80 % fueron utilizados
    # como conjunto de entrenamiento.

    cantidad_entrenamiento = int(
        len(referencia) * 0.80
    )

    entrenamiento = referencia.iloc[
        :cantidad_entrenamiento
    ]

    medias = entrenamiento[VARIABLES].mean()
    desviaciones = entrenamiento[VARIABLES].std()

    desviaciones = desviaciones.replace(0, 1)

    return medias, desviaciones


# ==========================================
# ANALIZAR EVENTOS
# ==========================================

def obtener_eventos(df):

    modelos = cargar_modelos()

    medias, desviaciones = obtener_referencia()

    datos = df.copy()

    datos = datos[
        (datos["sht31_valido"] == True) &
        (datos["ens160_valido"] == True)
    ].copy()

    datos = datos.dropna(subset=VARIABLES)

    X = datos[VARIABLES]

    resultados = {}

    # Desviación respecto a la media
    # del conjunto de entrenamiento.

    puntuaciones = (
        (X - medias).abs() / desviaciones
    )

    for nombre, modelo in modelos.items():

        predicciones = modelo.predict(X)

        eventos = datos[
            predicciones == -1
        ].copy()

        if eventos.empty:

            resultados[nombre] = pd.DataFrame()
            continue

        indices = eventos.index

        eventos["variable_mayor_desviacion"] = (
            puntuaciones.loc[indices]
            .idxmax(axis=1)
            .map(NOMBRES_VARIABLES)
        )

        eventos["magnitud_desviacion"] = (
            puntuaciones.loc[indices]
            .max(axis=1)
            .round(2)
        )

        eventos["modelo"] = nombre

        resultados[nombre] = eventos[
            [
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
        ].copy()

    return resultados
