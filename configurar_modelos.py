
import pandas as pd

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
from sklearn.svm import OneClassSVM
from sklearn.neighbors import LocalOutlierFactor

# Cargar conjunto de datos preparado
ruta = "datos_procesados/dataset_preparado.csv"
df = pd.read_csv(ruta)

# Definir variables de entrada
variables = [
    "tvoc",
    "eco2",
    "temperatura",
    "humedad"
]

# Verificar columnas necesarias
columnas_requeridas = variables + [
    "sht31_valido",
    "ens160_valido"
]

for columna in columnas_requeridas:
    if columna not in df.columns:
        raise ValueError(f"No existe la columna: {columna}")

# Conservar registros con ambos sensores válidos
df = df[
    (df["sht31_valido"] == True) &
    (df["ens160_valido"] == True)
].copy()

# Comprobar valores nulos
if df[variables].isnull().any().any():
    raise ValueError("Existen valores nulos en las variables de entrada.")

if len(df) < 21:
    raise ValueError("No hay suficientes registros para esta configuración.")

# Preparar variables
X = df[variables]

# Configurar modelos
modelos = {
    "Isolation Forest": Pipeline([
        ("escalador", StandardScaler()),
        ("modelo", IsolationForest(
            n_estimators=100,
            contamination="auto",
            random_state=42
        ))
    ]),

    "One-Class SVM": Pipeline([
        ("escalador", StandardScaler()),
        ("modelo", OneClassSVM(
            kernel="rbf",
            nu=0.05,
            gamma="scale"
        ))
    ]),

    "Local Outlier Factor": Pipeline([
        ("escalador", StandardScaler()),
        ("modelo", LocalOutlierFactor(
            n_neighbors=20,
            contamination="auto",
            novelty=True
        ))
    ])
}

# Mostrar configuración
print("CONFIGURACIÓN DE LOS MODELOS")
print("----------------------------")

print("Registros disponibles:", len(X))
print("Variables de entrada:", variables)

print("\nModelos configurados:")

for nombre, modelo in modelos.items():
    print("-", nombre)

print("\nConfiguración completada correctamente.")
print("Los modelos todavía no han sido entrenados.")
