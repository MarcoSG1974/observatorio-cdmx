import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN Y RUTAS
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_TVIVIENDA = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tvivienda.csv'
ARCHIVO_THOGAR = PROYECTO_ROOT / 'data' / 'raw' / 'enut_thogar.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '12_Vivienda_ENUT_Proc.csv'

APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENUT 2024: Vivienda (Patrón Dorado)...")
print(f"📂 Entrada TVIVIENDA: {ARCHIVO_TVIVIENDA}")
print(f"📂 Entrada THOGAR: {ARCHIVO_THOGAR}")

if not ARCHIVO_TVIVIENDA.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_TVIVIENDA}")
if not ARCHIVO_THOGAR.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_THOGAR}")

# ==========================================
# 2. CARGA DE TABLAS
# ==========================================
print("\n📂 Cargando tablas...")

cols_tvivienda = [
    'LLAVEVIV', 'CVE_ENT', 'FAC_VIV',
    'P1_1', 'P1_3', 'P1_3A', 'P1_4', 'P1_5', 'P1_8', 'P1_9', 'P1_10',
    'P1_11', 'P1_12', 'P1_13', 'P1_14',
    'P1_15_01', 'P1_15_02', 'P1_15_03', 'P1_15_04', 'P1_15_05',
    'P1_15_06', 'P1_15_07', 'P1_15_08', 'P1_15_09', 'P1_15_10'
]

df_viv = pd.read_csv(ARCHIVO_TVIVIENDA, low_memory=False, dtype=str, usecols=cols_tvivienda)
print(f"✅ TVIVIENDA cargado: {len(df_viv):,} registros")

cols_thogar = [
    'LLAVEVIV', 'LLAVEHOG',
    'P2_4_01', 'P2_4_02', 'P2_4_03', 'P2_4_04', 'P2_4_05', 'P2_4_05A',
    'P2_4_06', 'P2_4_07', 'P2_4_08', 'P2_4_09', 'P2_4_10',
    'P2_4_11', 'P2_4_12', 'P2_4_13', 'P2_4_14',
    'P3_14_1', 'P3_15_1', 'P3_16_1', 'P3_17_1', 'P3_18_2', 'P3_19_1',
    'P3_14_2', 'P3_15_2', 'P3_16_2', 'P3_17_2', 'P3_18_2', 'P3_19_2',
    'P3_14_3', 'P3_15_3', 'P3_16_3', 'P3_17_3', 'P3_18_3', 'P3_19_3',
    'P3_20_1', 'P3_20A_1', 'P3_20_2', 'P3_20A_2',
    'P3_20_3', 'P3_20A_3', 'P3_20_4', 'P3_20A_4',
    'P3_20_5', 'P3_20A_5', 'P3_20_6', 'P3_20A_6',
    'P3_20_7', 'P3_20A_7', 'P3_20_8', 'P3_20A_8'
]

# Cargar solo columnas que existan
cols_thogar_existentes = [c for c in cols_thogar if c in pd.read_csv(ARCHIVO_THOGAR, nrows=1).columns]
df_hogar = pd.read_csv(ARCHIVO_THOGAR, low_memory=False, dtype=str, usecols=cols_thogar_existentes)
print(f"✅ THOGAR cargado: {len(df_hogar):,} registros, {len(df_hogar.columns)} columnas")

# ==========================================
# 3. DICCIONARIO DE CÓDIGOS ESPECIALES (ENUT)
# ==========================================
DICCIONARIO_CODIGOS_ENUT = {
    # TVIVIENDA - Variables con 'b' (blanco por secuencia)
    'P1_5':  {'top_code': None, 'na_codes': ['b', '']},
    'P1_9':  {'top_code': None, 'na_codes': ['b', '']},
    'P1_13': {'top_code': None, 'na_codes': ['b', '']},
    
    # THOGAR - Equipamiento con 'b' o '9'
    'P2_4_05A': {'top_code': None, 'na_codes': ['b', '']},
    'P2_4_06':  {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # THOGAR - Personal doméstico
    'P3_14_1': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_14_2': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_14_3': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_15_1': {'top_code': None, 'na_codes': ['8', '9', 'b', '']},
    'P3_15_2': {'top_code': None, 'na_codes': ['8', '9', 'b', '']},
    'P3_15_3': {'top_code': None, 'na_codes': ['8', '9', 'b', '']},
    
    # Horas trabajadas (top-code = 97)
    'P3_16_1': {'top_code': 97, 'na_codes': ['99', 'b', ''], 'min_valido': 0, 'max_valido': 96},
    'P3_16_2': {'top_code': 97, 'na_codes': ['99', 'b', ''], 'min_valido': 0, 'max_valido': 96},
    'P3_16_3': {'top_code': 97, 'na_codes': ['99', 'b', ''], 'min_valido': 2, 'max_valido': 72},
    
    # Pagos (top-code = 98000)
    'P3_17_1': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 20, 'max_valido': 25000},
    'P3_17_2': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 60, 'max_valido': 13000},
    'P3_17_3': {'top_code': 98000, 'na_codes': ['99999', 'b', ''], 'min_valido': 150, 'max_valido': 7500},
    
    # Es enfermera
    'P3_18_2': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_18_3': {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # Quién se encarga
    'P3_19_1': {'top_code': None, 'na_codes': ['b', '']},
    'P3_19_2': {'top_code': None, 'na_codes': ['b', '']},
    'P3_19_3': {'top_code': None, 'na_codes': ['b', '']},
    
    # Recibió dinero (P3_20_X)
    'P3_20_1': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_2': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_3': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_4': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_5': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_6': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_7': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_20_8': {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # Cantidades recibidas (top-code = 980000)
    'P3_20A_1': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 6, 'max_valido': 152000},
    'P3_20A_2': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 1, 'max_valido': 840000},
    'P3_20A_3': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 200, 'max_valido': 210000},
    'P3_20A_4': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 100, 'max_valido': 216000},
    'P3_20A_5': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 500, 'max_valido': 600000},
    'P3_20A_6': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 60, 'max_valido': 140000},
    'P3_20A_7': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 20, 'max_valido': 99999},
    'P3_20A_8': {'top_code': 980000, 'na_codes': ['999999', 'b', ''], 'min_valido': 100, 'max_valido': 600000},
}

# ==========================================
# 3.1 FUNCIÓN MAESTRA DE PROCESAMIENTO CON FLAGS
# ==========================================
def procesar_con_flag(df, col, top_code=None, na_codes=None, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NaN para NA, top-code preservado)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    - {col}_NA:  bandera 1 si es código NA (b, 9, 99, etc.), 0 en otro caso
    """
    if na_codes is None:
        na_codes = ['b', '']
    
    # Convertir a numérico (textos como 'b' se vuelven NaN)
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear banderas ANTES de nulificar
    flag_top = f"{col}_TOP"
    flag_na = f"{col}_NA"
    
    if top_code is not None:
        df[flag_top] = (val == top_code).astype(int)
    else:
        df[flag_top] = 0
    
    # Detectar códigos NA
    df[flag_na] = 0
    for codigo in na_codes:
        if codigo == '':
            es_na = df[col].astype(str).str.strip() == ''
        else:
            es_na = df[col].astype(str) == str(codigo)
        df.loc[es_na, flag_na] = 1
        val = val.where(~es_na, np.nan)
        df.loc[es_na, flag_top] = 0
    
    # Validar rango (si se especifica)
    if min_valido is not None and max_valido is not None:
        fuera_rango = (val < min_valido) | (val > max_valido)
        fuera_rango = fuera_rango & (val != top_code) if top_code else fuera_rango
        val = val.where(~fuera_rango, 0)
    
    # Asignar columna numérica
    df[f"{col}_NUM"] = val
    
    return df

# ==========================================
# 4. FILTRO CDMX
# ==========================================
print("\n🏙️ Filtrando CDMX (CVE_ENT = '09')...")
df_viv = df_viv[df_viv['CVE_ENT'] == '09'].copy()
print(f"✅ TVIVIENDA CDMX: {len(df_viv):,} viviendas")

# ==========================================
# 5. APLICAR PROCESAMIENTO CON FLAGS A TVIVIENDA
# ==========================================
print("\n🔧 Procesando variables TVIVIENDA con flags...")

# Variables simples de TVIVIENDA (sin top-code, solo NA)
for col in ['P1_5', 'P1_9', 'P1_13']:
    if col in df_viv.columns:
        df_viv = procesar_con_flag(df_viv, col, **DICCIONARIO_CODIGOS_ENUT[col])

# Variables numéricas simples (sin códigos especiales)
for col in ['P1_1', 'P1_3', 'P1_3A', 'P1_4', 'P1_8', 'P1_10', 'P1_11', 'P1_12', 'P1_14',
            'P1_15_01', 'P1_15_02', 'P1_15_03', 'P1_15_04', 'P1_15_05',
            'P1_15_06', 'P1_15_07', 'P1_15_08', 'P1_15_09', 'P1_15_10']:
    if col in df_viv.columns:
        df_viv[f"{col}_NUM"] = pd.to_numeric(df_viv[col], errors='coerce').fillna(0)
        df_viv[f"{col}_TOP"] = 0
        df_viv[f"{col}_NA"] = 0

# Factor de expansión
df_viv['FAC_VIV_NUM'] = pd.to_numeric(df_viv['FAC_VIV'], errors='coerce').fillna(1)

print("✅ TVIVIENDA procesada")

# ==========================================
# 6. APLICAR PROCESAMIENTO CON FLAGS A THOGAR
# ==========================================
print("\n🔧 Procesando variables THOGAR con flags...")

for col, config in DICCIONARIO_CODIGOS_ENUT.items():
    if col in df_hogar.columns and col.startswith('P3_'):
        df_hogar = procesar_con_flag(df_hogar, col, **config)

# Equipamiento simple (1/2, sin códigos especiales excepto P2_4_05A y P2_4_06)
equipamiento_simple = ['P2_4_01', 'P2_4_02', 'P2_4_03', 'P2_4_04', 'P2_4_05',
                       'P2_4_07', 'P2_4_08', 'P2_4_09', 'P2_4_10',
                       'P2_4_11', 'P2_4_12', 'P2_4_13', 'P2_4_14']
for col in equipamiento_simple:
    if col in df_hogar.columns:
        df_hogar[f"{col}_NUM"] = pd.to_numeric(df_hogar[col], errors='coerce').fillna(0)
        df_hogar[f"{col}_TOP"] = 0
        df_hogar[f"{col}_NA"] = 0

# Equipamiento con códigos especiales
for col in ['P2_4_05A', 'P2_4_06']:
    if col in df_hogar.columns:
        df_hogar = procesar_con_flag(df_hogar, col, **DICCIONARIO_CODIGOS_ENUT[col])

print("✅ THOGAR procesado")

# ==========================================
# 7. AGREGACIONES DE THOGAR POR LLAVEVIV
# ==========================================
print("\n🔧 Agregando variables de equipamiento por vivienda...")

def agg_any(grupo, col_num, col_na):
    """1 si ALGÚN hogar tiene el bien (excluyendo NA)"""
    tiene = (grupo[col_num] == 1).any()
    return 1 if tiene else 0

def agg_all_no(grupo, col_num):
    """1 si TODOS los hogares NO tienen el bien"""
    return 1 if (grupo[col_num] == 2).all() else 0

# Usar las columnas _NUM ya procesadas
agg_hogar = df_hogar.groupby('LLAVEVIV').apply(lambda g: pd.Series({
    # Equipamiento básico (cualquier hogar lo tiene)
    'TV_ANY':         agg_any(g, 'P2_4_01_NUM', 'P2_4_01_NA'),
    'REFRI_ANY':      agg_any(g, 'P2_4_04_NUM', 'P2_4_04_NA'),
    'LAVAD_ANY':      agg_any(g, 'P2_4_05_NUM', 'P2_4_05_NA'),
    'LAVAD_AUTO_ANY': agg_any(g, 'P2_4_05A_NUM', 'P2_4_05A_NA') if 'P2_4_05A_NUM' in g.columns else 0,
    'SECAD_ANY':      agg_any(g, 'P2_4_06_NUM', 'P2_4_06_NA') if 'P2_4_06_NUM' in g.columns else 0,
    'HMICRO_ANY':     agg_any(g, 'P2_4_07_NUM', 'P2_4_07_NA'),
    'AUTOM_ANY':      agg_any(g, 'P2_4_08_NUM', 'P2_4_08_NA'),
    'MOTO_ANY':       agg_any(g, 'P2_4_09_NUM', 'P2_4_09_NA'),
    'BICI_ANY':       agg_any(g, 'P2_4_10_NUM', 'P2_4_10_NA'),
    'PC_ANY':         agg_any(g, 'P2_4_11_NUM', 'P2_4_11_NA'),
    'CEL_ANY':        agg_any(g, 'P2_4_12_NUM', 'P2_4_12_NA'),
    'INTER_ANY':      agg_any(g, 'P2_4_13_NUM', 'P2_4_13_NA'),
    'STREAM_ANY':     agg_any(g, 'P2_4_14_NUM', 'P2_4_14_NA'),
    # Banderas de carencia (todos los hogares NO tienen)
    'SIN_AUTO_ALL':   agg_all_no(g, 'P2_4_08_NUM') & agg_all_no(g, 'P2_4_09_NUM'),
    'SIN_PC_INTER_ALL': agg_all_no(g, 'P2_4_11_NUM') & agg_all_no(g, 'P2_4_13_NUM'),
    # Conteo de hogares con personal doméstico
    'HOG_CON_PERSONAL_DOM': ((g['P3_14_1_NUM'] == 1) if 'P3_14_1_NUM' in g.columns else pd.Series([0]*len(g))).sum(),
    # Total de horas trabajadas personal doméstico (suma, excluyendo NA)
    'HRS_PERSONAL_DOM': g['P3_16_1_NUM'].sum() if 'P3_16_1_NUM' in g.columns else 0,
    # Pago semanal personal doméstico
    'PAGO_PERSONAL_DOM': g['P3_17_1_NUM'].sum() if 'P3_17_1_NUM' in g.columns else 0,
    # Top-coded flags (suma de hogares con top-code)
    'HRS_PERSONAL_DOM_TOP': g['P3_16_1_TOP'].sum() if 'P3_16_1_TOP' in g.columns else 0,
    'PAGO_PERSONAL_DOM_TOP': g['P3_17_1_TOP'].sum() if 'P3_17_1_TOP' in g.columns else 0,
    # NA flags (suma de hogares con NA)
    'HRS_PERSONAL_DOM_NA': g['P3_16_1_NA'].sum() if 'P3_16_1_NA' in g.columns else 0,
    'PAGO_PERSONAL_DOM_NA': g['P3_17_1_NA'].sum() if 'P3_17_1_NA' in g.columns else 0,
})).reset_index()

print(f"   ✅ Agregaciones completadas para {len(agg_hogar):,} viviendas")

df_viv = df_viv.merge(agg_hogar, on='LLAVEVIV', how='left')

# ==========================================
# 8. CONSTRUCCIÓN DE VARIABLES DE VIVIENDA
# ==========================================
print("\n🏠 Construyendo variables de vivienda...")

# Piso
df_viv['VIV_PISO_DT'] = np.where(df_viv['P1_1_NUM'].isin([2, 3]), 1, 0)
df_viv['VIV_PISO_TI'] = np.where(df_viv['P1_1_NUM'] == 1, 1, 0)

# Dormitorios
df_viv['VIV_1_DORM'] = np.where(df_viv['P1_3_NUM'] == 1, 1, 0)
df_viv['VIV_2MAS_DORM'] = np.where(df_viv['P1_3_NUM'] >= 2, df_viv['P1_3_NUM'], 0)

# Cuartos totales
df_viv['VIV_1_CUART'] = np.where(df_viv['P1_3A_NUM'] == 1, 1, 0)
df_viv['VIV_2_CUART'] = np.where(df_viv['P1_3A_NUM'] == 2, 1, 0)
df_viv['VIV_3MAS_CUART'] = np.where(df_viv['P1_3A_NUM'] >= 3, df_viv['P1_3A_NUM'], 0)

# Energía
df_viv['VIV_CON_ELEC'] = np.where(df_viv['P1_11_NUM'] == 1, 1, 0)
df_viv['VIV_SIN_ELEC'] = np.where(df_viv['P1_11_NUM'] == 2, 1, 0)

# Agua
df_viv['VIV_AGUA_DV'] = np.where(df_viv['P1_4_NUM'] == 1, 1, 0)
df_viv['VIV_AGUA_FV'] = np.where(df_viv['P1_4_NUM'] == 2, 1, 0)
df_viv['VIV_AGUA_SP'] = np.where(df_viv['P1_5_NUM'] == 1, 1, 0)

# Almacenamiento de agua
df_viv['VIV_TINACO'] = np.where(df_viv['P1_15_04_NUM'] == 1, 1, 0)
df_viv['VIV_CISTER'] = np.where(df_viv['P1_15_05_NUM'] == 1, 1, 0)

# Sanitario
df_viv['VIV_EXCUSADO'] = np.where(df_viv['P1_8_NUM'] == 1, 1, 0)
df_viv['VIV_LETRINA'] = np.where(df_viv['P1_8_NUM'] == 2, 1, 0)

# Drenaje
df_viv['VIV_DRENAJE'] = np.where(df_viv['P1_10_NUM'] == 1, 1, 0)
df_viv['VIV_SIN_DREN'] = np.where(df_viv['P1_10_NUM'].isin([2, 3, 4, 5]), 1, 0)

# Equipamiento (ya vienen de las agregaciones)
for col in ['REFRI_ANY', 'LAVAD_ANY', 'HMICRO_ANY', 'AUTOM_ANY', 'MOTO_ANY',
            'TV_ANY', 'PC_ANY', 'CEL_ANY', 'INTER_ANY', 'SIN_AUTO_ALL', 'SIN_PC_INTER_ALL']:
    df_viv[f'VIV_{col}'] = df_viv[col].fillna(0).astype(int)

# Mapeo a nomenclatura final
df_viv['VIV_REFRI'] = df_viv['VIV_REFRI_ANY']
df_viv['VIV_LAVAD'] = df_viv['VIV_LAVAD_ANY']
df_viv['VIV_HMICRO'] = df_viv['VIV_HMICRO_ANY']
df_viv['VIV_AUTOM'] = df_viv['VIV_AUTOM_ANY']
df_viv['VIV_MOTO'] = df_viv['VIV_MOTO_ANY']
df_viv['VIV_TV'] = df_viv['VIV_TV_ANY']
df_viv['VIV_PC'] = df_viv['VIV_PC_ANY']
df_viv['VIV_CEL'] = df_viv['VIV_CEL_ANY']
df_viv['VIV_INTER'] = df_viv['VIV_INTER_ANY']
df_viv['VIV_SIN_AUTO_MOTO'] = df_viv['VIV_SIN_AUTO_ALL']
df_viv['VIV_SIN_PC_INTER'] = df_viv['VIV_SIN_PC_INTER_ALL']

print("✅ Variables de vivienda construidas")

# ==========================================
# 9. BLOQUE DE INCONSISTENCIAS
# ==========================================
print("\n🔍 Detectando inconsistencias lógicas...")

df_viv['VIV_INCONSIST_ELEC_REFRI'] = np.where(
    (df_viv['VIV_SIN_ELEC'] == 1) & (df_viv['VIV_REFRI'] == 1), 1, 0
)

df_viv['VIV_INCONSIST_AGUA_ALMAC'] = np.where(
    (df_viv['P1_4_NUM'] == 3) & ((df_viv['VIV_TINACO'] == 1) | (df_viv['VIV_CISTER'] == 1)), 1, 0
)

df_viv['VIV_INCONSIST_DREN_LETRINA'] = np.where(
    (df_viv['VIV_DRENAJE'] == 1) & (df_viv['VIV_LETRINA'] == 1), 1, 0
)

df_viv['VIV_INCONSIST_LETRINA_CISTER'] = np.where(
    (df_viv['VIV_LETRINA'] == 1) & (df_viv['VIV_CISTER'] == 1), 1, 0
)

df_viv['VIV_TOTAL_INCONSIST'] = (
    df_viv['VIV_INCONSIST_ELEC_REFRI'] +
    df_viv['VIV_INCONSIST_AGUA_ALMAC'] +
    df_viv['VIV_INCONSIST_DREN_LETRINA'] +
    df_viv['VIV_INCONSIST_LETRINA_CISTER']
)

n_inconsist = (df_viv['VIV_TOTAL_INCONSIST'] > 0).sum()
print(f"   ⚠️  Viviendas con al menos una inconsistencia: {n_inconsist} ({n_inconsist/len(df_viv)*100:.2f}%)")

# ==========================================
# 10. BLOQUE UNIVERSAL DE EXPANSIÓN (CORREGIDO)
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    
    factor_col = 'FAC_VIV_NUM'
    if factor_col not in df_viv.columns:
        raise ValueError("❌ Error: No se encontró FAC_VIV_NUM.")
    
    df_viv[factor_col] = pd.to_numeric(df_viv[factor_col], errors='coerce').fillna(1)
    
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', 'CVE_ENT', factor_col]
    cols_a_expandir = [col for col in df_viv.columns if col not in llaves_y_factores]
    
    for col in cols_a_expandir:
        df_viv[col] = pd.to_numeric(df_viv[col], errors='coerce').fillna(0) * df_viv[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}'")
    print(f"   📊 Total estimado (Viviendas): {df_viv[factor_col].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 11. REORDENAMIENTO DE COLUMNAS (PATRÓN DORADO)
# ==========================================
print("\n💾 Reordenando columnas finales...")

orden_columnas = [
    'LLAVEVIV', 'CVE_ENT', 'FAC_VIV_NUM',
    
    # Piso
    'VIV_PISO_DT', 'VIV_PISO_TI',
    # Dormitorios
    'VIV_1_DORM', 'VIV_2MAS_DORM',
    # Cuartos
    'VIV_1_CUART', 'VIV_2_CUART', 'VIV_3MAS_CUART',
    # Energía
    'VIV_CON_ELEC', 'VIV_SIN_ELEC',
    # Agua
    'VIV_AGUA_DV', 'VIV_AGUA_FV', 'VIV_AGUA_SP',
    # Almacenamiento
    'VIV_TINACO', 'VIV_CISTER',
    # Sanitario
    'VIV_EXCUSADO', 'VIV_LETRINA',
    # Drenaje
    'VIV_DRENAJE', 'VIV_SIN_DREN',
    # Equipamiento
    'VIV_REFRI', 'VIV_LAVAD', 'VIV_HMICRO',
    'VIV_AUTOM', 'VIV_MOTO', 'VIV_TV', 'VIV_PC', 'VIV_CEL', 'VIV_INTER',
    'VIV_SIN_AUTO_MOTO', 'VIV_SIN_PC_INTER',
    # Personal doméstico
    'HOG_CON_PERSONAL_DOM', 'HRS_PERSONAL_DOM', 'PAGO_PERSONAL_DOM',
    # Inconsistencias
    'VIV_INCONSIST_ELEC_REFRI', 'VIV_INCONSIST_AGUA_ALMAC',
    'VIV_INCONSIST_DREN_LETRINA', 'VIV_INCONSIST_LETRINA_CISTER',
    'VIV_TOTAL_INCONSIST',
]

# Filtrar solo columnas existentes
orden_columnas = [col for col in orden_columnas if col in df_viv.columns]

# Agregar columnas _NUM, _TOP, _NA al final (trazabilidad)
cols_auxiliares = [col for col in df_viv.columns 
                   if col.endswith('_NUM') or col.endswith('_TOP') or col.endswith('_NA')]
cols_auxiliares = [c for c in cols_auxiliares if c not in orden_columnas]

orden_final = orden_columnas + cols_auxiliares

df_final = df_viv[orden_final].copy()
print(f"✅ Columnas reordenadas: {len(orden_columnas)} principales + {len(cols_auxiliares)} auxiliares")

# ==========================================
# 12. GUARDADO
# ==========================================
ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')

print(f"\n✅ Script completado!")
print(f"📊 Total de viviendas procesadas: {len(df_final):,}")
print(f"📊 Columnas generadas: {len(df_final.columns)}")
print(f"📂 Archivo guardado: {ARCHIVO_SALIDA}")

# ==========================================
# 13. VALIDACIÓN Y REPORTE
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN")
print("="*60)

print(f"\n🔍 Características físicas:")
print(f"   - Piso de cemento/mosaico: {df_final['VIV_PISO_DT'].sum():,} ({df_final['VIV_PISO_DT'].mean()*100:.1f}%)")
print(f"   - Piso de tierra: {df_final['VIV_PISO_TI'].sum():,} ({df_final['VIV_PISO_TI'].mean()*100:.1f}%)")

print(f"\n🔍 Servicios básicos:")
print(f"   - Con energía eléctrica: {df_final['VIV_CON_ELEC'].sum():,} ({df_final['VIV_CON_ELEC'].mean()*100:.1f}%)")
print(f"   - Agua dentro de la vivienda: {df_final['VIV_AGUA_DV'].sum():,} ({df_final['VIV_AGUA_DV'].mean()*100:.1f}%)")
print(f"   - Con excusado: {df_final['VIV_EXCUSADO'].sum():,} ({df_final['VIV_EXCUSADO'].mean()*100:.1f}%)")
print(f"   - Con drenaje: {df_final['VIV_DRENAJE'].sum():,} ({df_final['VIV_DRENAJE'].mean()*100:.1f}%)")

print(f"\n🔍 Equipamiento:")
print(f"   - Con refrigerador: {df_final['VIV_REFRI'].sum():,} ({df_final['VIV_REFRI'].mean()*100:.1f}%)")
print(f"   - Con lavadora: {df_final['VIV_LAVAD'].sum():,} ({df_final['VIV_LAVAD'].mean()*100:.1f}%)")
print(f"   - Con automóvil: {df_final['VIV_AUTOM'].sum():,} ({df_final['VIV_AUTOM'].mean()*100:.1f}%)")
print(f"   - Con internet: {df_final['VIV_INTER'].sum():,} ({df_final['VIV_INTER'].mean()*100:.1f}%)")

print(f"\n🔍 Calidad de datos (códigos NA detectados):")
na_cols = [c for c in df_final.columns if c.endswith('_NA') and df_final[c].sum() > 0]
for col in na_cols[:10]:  # Mostrar los primeros 10
    print(f"   - {col}: {df_final[col].sum():,} registros con NA")

print(f"\n🔍 Top-coded detectados:")
top_cols = [c for c in df_final.columns if c.endswith('_TOP') and df_final[c].sum() > 0]
for col in top_cols:
    print(f"   - {col}: {df_final[col].sum():,} registros top-coded")

print(f"\n🔍 Inconsistencias:")
print(f"   - Viviendas con inconsistencias: {(df_final['VIV_TOTAL_INCONSIST'] > 0).sum():,}")

print("="*60)