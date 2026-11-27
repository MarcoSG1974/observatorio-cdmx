import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# 1. CONFIGURACIÓN Y RUTAS
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_TPOB_CUI = PROYECTO_ROOT / 'data' / 'raw' / 'TPOB_CUI.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '9_Oferta_Cuid_ENASIC_Proc.csv'

APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENASIC 2022: Pobl_Oferta_Cuid...")
print(f"📂 Entrada: {ARCHIVO_TPOB_CUI}")

if not ARCHIVO_TPOB_CUI.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_TPOB_CUI}")

# ==========================================
# 2. CARGA DE TABLA
# ==========================================
print("\n📂 Cargando tabla TPOB_CUI...")

cols_tpobcui = [
    'LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD', 'SEXO', 'EDAD', 'FAC_CUI',
    # Variables derivadas
    'COND_DISC', 'PB_CDISC', 'PB_C0005', 'PB_C0617', 'PB_C60MA',
    'CPEA', 'CT_NHA',
    # Características laborales
    'P5_6', 'P5_8', 'P5_10_6', 'P5_11', 'P5_11A',
    # Cuidados a otros hogares
    'FILTRO6_9',
    'P6_32_1', 'P6_33_1', 'P6_34_1', 'P6_34A_1', 'P6_36_1',
    'P6_32_2', 'P6_33_2', 'P6_34_2', 'P6_34A_2',
    'P6_32_3', 'P6_33_3', 'P6_34_3', 'P6_34A_3', 'P6_36_3',
    # Disposición
    'P6_47', 'P6_48'
]

df = pd.read_csv(ARCHIVO_TPOB_CUI, low_memory=False, dtype=str, usecols=cols_tpobcui)
print(f"✅ TPOB_CUI cargado: {len(df):,} registros, {len(df.columns)} columnas")

# ==========================================
# 2.5 CONVERSIÓN DE FACTOR DE EXPANSIÓN
# ==========================================
if 'FAC_CUI' in df.columns:
    df['FAC_CUI'] = pd.to_numeric(df['FAC_CUI'], errors='coerce').fillna(1)
    print(f"✅ FAC_CUI convertido a numérico (rango: {df['FAC_CUI'].min():.0f} - {df['FAC_CUI'].max():.0f})")

# ==========================================
# 3. CONVERSIÓN NUMÉRICA Y MANEJO DE CÓDIGOS ESPECIALES
# ==========================================
print("\n🔧 Convirtiendo a numérico y manejando códigos especiales...")

# Edad numérica
df['EDAD_NUM'] = pd.to_numeric(df['EDAD'], errors='coerce').fillna(0).astype(int)

# ==========================================
# 3.1 DICCIONARIO DE CÓDIGOS ESPECIALES
# ==========================================
# Estructura: {columna: {'top_code': valor, 'na_codes': [lista]}}
DICCIONARIO_CODIGOS = {
    # Ingresos laborales
    'P5_11': {
        'top_code': 98000,
        'na_codes': ['99888', 'b', ''],
        'min_valido': 2,       # 00002
        'max_valido': 95000
    },
    # Horas de cuidado (top-code = 98 en las tres)
    'P6_33_1': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 96},
    'P6_33_2': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 84},
    'P6_33_3': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 92},
    # Apoyos económicos (top-code = 9000)
    'P6_34A_1': {'top_code': 9000, 'na_codes': ['9888', 'b', ''], 'min_valido': 100, 'max_valido': 3000},
    'P6_34A_2': {'top_code': 9000, 'na_codes': ['9888', 'b', ''], 'min_valido': 50, 'max_valido': 3200},
    'P6_34A_3': {'top_code': 9000, 'na_codes': ['9888', '9999', 'b', ''], 'min_valido': 100, 'max_valido': 8000},
}

def procesar_con_flag(df, col, top_code, na_codes, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NA donde aplica)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    
    Reglas:
    1. Los códigos en na_codes → NaN en _NUM, 0 en _TOP
    2. El valor top_code → se mantiene en _NUM, 1 en _TOP
    3. Valores fuera de [min_valido, max_valido] → 0 en _NUM, 0 en _TOP
    4. Valores válidos → se mantienen en _NUM, 0 en _TOP
    """
    # Convertir a numérico (textos como 'b' se vuelven NaN)
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear bandera de top-code ANTES de nulificar NA
    flag_col = f"{col}_TOP"
    df[flag_col] = (val == top_code).astype(int)
    
    # Forzar NaN en códigos NA (incluyendo el string original)
    for codigo in na_codes:
        if codigo == '':
            # Manejar celdas vacías
            val = val.where(df[col].astype(str).str.strip() != '', np.nan)
            df.loc[df[col].astype(str).str.strip() == '', flag_col] = 0
        else:
            val = val.where(df[col].astype(str) != str(codigo), np.nan)
            df.loc[df[col].astype(str) == str(codigo), flag_col] = 0
    
    # Validar rango (si se especifica)
    if min_valido is not None and max_valido is not None:
        # Valores fuera de rango (pero no top-code ni NA) → 0
        fuera_rango = (val < min_valido) | (val > max_valido)
        # No nulificar el top-code
        fuera_rango = fuera_rango & (val != top_code)
        val = val.where(~fuera_rango, 0)
        df.loc[fuera_rango, flag_col] = 0
    
    # Asignar columna numérica
    num_col = f"{col}_NUM"
    df[num_col] = val
    
    return df

# ==========================================
# 3.2 APLICAR CONVERSIÓN A VARIABLES CLAVE
# ==========================================
for col, config in DICCIONARIO_CODIGOS.items():
    df = procesar_con_flag(
        df, col,
        top_code=config['top_code'],
        na_codes=config['na_codes'],
        min_valido=config.get('min_valido'),
        max_valido=config.get('max_valido')
    )

# Periodo de ingreso (P5_11A): 1=7 días, 2=15, 3=30, 4=360
df['PERIODO_DIAS'] = 0
df.loc[df['P5_11A'] == '1', 'PERIODO_DIAS'] = 7
df.loc[df['P5_11A'] == '2', 'PERIODO_DIAS'] = 15
df.loc[df['P5_11A'] == '3', 'PERIODO_DIAS'] = 30
df.loc[df['P5_11A'] == '4', 'PERIODO_DIAS'] = 360

# Resumen de top-coded detectados
print(f"   📊 Registros con ingreso top-coded (98000): {df['P5_11_TOP'].sum():,}")
print(f"   📊 Registros con horas top-coded DISC (98): {df['P6_33_1_TOP'].sum():,}")
print(f"   📊 Registros con horas top-coded 0-17 (98): {df['P6_33_2_TOP'].sum():,}")
print(f"   📊 Registros con horas top-coded 60+ (98): {df['P6_33_3_TOP'].sum():,}")
print("✅ Conversión y manejo de códigos completada")

# ==========================================
# 4. BANDERAS BASE DE POBLACIÓN
# ==========================================
print("\n🏗️ Construyendo banderas base de población...")

# CPEA: 1=PEA, 2=PE_INAC | SEXO: 1=Hombre, 2=Mujer
df['PEA_F'] = np.where((df['SEXO'] == '2') & (df['CPEA'] == '1'), 1, 0)
df['PEA_M'] = np.where((df['SEXO'] == '1') & (df['CPEA'] == '1'), 1, 0)
df['PE_INAC_F'] = np.where((df['SEXO'] == '2') & (df['CPEA'] == '2'), 1, 0)
df['PE_INAC_M'] = np.where((df['SEXO'] == '1') & (df['CPEA'] == '2'), 1, 0)

for col in ['PEA_F', 'PEA_M', 'PE_INAC_F', 'PE_INAC_M']:
    print(f"   📊 {col}: {df[col].sum():,} ({df[col].mean()*100:.1f}%)")

# ==========================================
# 5. FUNCIÓN MAESTRA DE OFERTA (CORREGIDA)
# ==========================================
def procesar_grupo_oferta(df, suffix, mask_pob):
    """
    Procesa la oferta de cuidado para un grupo específico.
    
    CORRECCIONES APLICADAS:
    1. Filtro de cuidado a otros hogares: P6_32_x directamente (no PB_*)
    2. Horas de cuidado: P6_33_x (no P6_32_x)
    3. Uso de columnas _NUM para cálculos (limpias de NA)
    """
    print(f"   📊 Procesando grupo: {suffix}...")
    
    # --- 5.1. Actividad económica reciente ---
    df[f'OFERTA_{suffix}_CACT'] = np.where(
        mask_pob & df['P5_8'].isin(['1','2','3','4','5','6']), 1, 0
    )
    df[f'OFERTA_{suffix}_CACT_SS'] = np.where(
        mask_pob & (df['P5_10_6'] == '1'), 1, 0
    )
    df[f'OFERTA_{suffix}_SACT'] = np.where(
        mask_pob & (df['P5_8'] == '7'), 1, 0
    )
    
    # --- 5.2. Ingresos y Periodo ---
    df[f'OFERTA_ING_{suffix}'] = np.where(
        mask_pob, df['P5_11_NUM'], 0
    )
    df[f'OFERTA_PERIODO_ING_{suffix}'] = np.where(
        mask_pob, df['PERIODO_DIAS'], 0
    )
    
    # Ingreso diario normalizado (evitar división por cero)
    df[f'OFERTA_ING_DIARIO_{suffix}'] = np.where(
        mask_pob & (df['PERIODO_DIAS'] > 0),
        df['P5_11_NUM'] / df['PERIODO_DIAS'],
        0
    )
    
    # --- 5.3. Cuidado a otros hogares (FILTRO6_9) ---
    df[f'OFERTA_CUID_EXT_{suffix}'] = np.where(
        mask_pob & (df['FILTRO6_9'] == '1'), 1, 0
    )
    
    # --- 5.4. Discapacidad / Enfermedad en OTROS HOGARES ---
    # CORRECCIÓN 1: Filtro directo por P6_32_1 (no PB_CDISC)
    df[f'OFERTA_CUID_EXT_{suffix}_DISC_ENF'] = np.where(
        mask_pob & (df['P6_32_1'] == '1'), 1, 0
    )
    # CORRECCIÓN 2: Horas desde P6_33_1_NUM (no P6_32_1)
    df[f'OFERTA_HRS_CUID_{suffix}_DISC_ENF'] = np.where(
        mask_pob & (df['P6_32_1'] == '1'), df['P6_33_1_NUM'], 0
    )
    df[f'OFERTA_ING_{suffix}_DISC_ENF'] = np.where(
        mask_pob & (df['P6_34_1'] == '1'), df['P6_34A_1_NUM'], 0
    )
    df[f'OFERTA_CUID_EXT_{suffix}_CAPAC_DISC_ENF'] = np.where(
        mask_pob & (df['P6_32_1'] == '1') & (df['P6_36_1'] == '1'), 1, 0
    )
    
    # --- 5.5. Niños 0-17 años en OTROS HOGARES ---
    # CORRECCIÓN 1: Filtro directo por P6_32_2 (no PB_C0005/PB_C0617)
    df[f'OFERTA_CUID_EXT_{suffix}_0A17'] = np.where(
        mask_pob & (df['P6_32_2'] == '1'), 1, 0
    )
    # CORRECCIÓN 2: Horas desde P6_33_2_NUM
    df[f'OFERTA_HRS_CUID_{suffix}_0A17'] = np.where(
        mask_pob & (df['P6_32_2'] == '1'), df['P6_33_2_NUM'], 0
    )
    df[f'OFERTA_ING_{suffix}_0A17'] = np.where(
        mask_pob & (df['P6_34_2'] == '1'), df['P6_34A_2_NUM'], 0
    )
    
    # --- 5.6. Adultos Mayores 60+ en OTROS HOGARES ---
    # CORRECCIÓN 1: Filtro directo por P6_32_3 (no PB_C60MA)
    df[f'OFERTA_CUID_EXT_{suffix}_60+'] = np.where(
        mask_pob & (df['P6_32_3'] == '1'), 1, 0
    )
    # CORRECCIÓN 2: Horas desde P6_33_3_NUM
    df[f'OFERTA_HRS_CUID_{suffix}_60+'] = np.where(
        mask_pob & (df['P6_32_3'] == '1'), df['P6_33_3_NUM'], 0
    )
    df[f'OFERTA_ING_{suffix}_60+'] = np.where(
        mask_pob & (df['P6_34_3'] == '1'), df['P6_34A_3_NUM'], 0
    )
    
    # Capacitación 60+
    df[f'OFERTA_CUID_EXT_{suffix}_CAPAC_60+'] = np.where(
        mask_pob & (df['P6_32_3'] == '1') & (df['P6_36_3'] == '1'), 1, 0
    )
    
    # --- 5.7. Disposición ---
    df[f'OFERTA_DISP_PROF_{suffix}'] = np.where(
    (df[f'OFERTA_CUID_EXT_{suffix}'] == 1) & (df['P6_47'] == '1'), 1, 0
    )
    df[f'OFERTA_DISP_CAP_{suffix}'] = np.where(
        (df[f'OFERTA_CUID_EXT_{suffix}'] == 1) & (df['P6_48'] == '1'), 1, 0
    )

# ==========================================
# 6. EJECUCIÓN POR GRUPO
# ==========================================
print("\n🚀 Aplicando función maestra a los 4 grupos...")

procesar_grupo_oferta(df, 'PEA_F', df['PEA_F'] == 1)
procesar_grupo_oferta(df, 'PEA_M', df['PEA_M'] == 1)
procesar_grupo_oferta(df, 'PE_INAC_F', df['PE_INAC_F'] == 1)
procesar_grupo_oferta(df, 'PE_INAC_M', df['PE_INAC_M'] == 1)

# Defragmentar
df = df.copy()
print("✅ DataFrame defragmentado")

# ==========================================
# 7. BLOQUE UNIVERSAL DE EXPANSIÓN
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    factor_col = 'FAC_CUI'
    if factor_col not in df.columns:
        raise ValueError("❌ Error: No se encontró FAC_CUI.")
    
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD', factor_col]
    cols_a_expandir = [col for col in df.columns if col not in llaves_y_factores]
    
    for col in cols_a_expandir:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0) * df[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}'")
    print(f"   📊 Población estimada: {df[factor_col].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 8. REORDENAMIENTO DE COLUMNAS
# ==========================================
print("\n💾 Reordenando columnas finales...")

orden_columnas = [
    # Identificadores y factores
    'LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD', 'FAC_CUI',
    # Variables demográficas base
    'SEXO', 'EDAD_NUM', 'COND_DISC',
    # Variables derivadas de filtros
    'PB_CDISC', 'PB_C0005', 'PB_C0617', 'PB_C60MA', 'CPEA', 'CT_NHA',
    
    # ==========================================
    # GRUPO PEA_F (Mujer Económicamente Activa)
    # ==========================================
    'PEA_F',
    'OFERTA_PEA_F_CACT', 'OFERTA_PEA_F_CACT_SS', 'OFERTA_ING_PEA_F',
    'OFERTA_PERIODO_ING_PEA_F', 'OFERTA_ING_DIARIO_PEA_F', 'OFERTA_PEA_F_SACT',
    'OFERTA_CUID_EXT_PEA_F',
    'OFERTA_CUID_EXT_PEA_F_DISC_ENF', 'OFERTA_HRS_CUID_PEA_F_DISC_ENF',
    'OFERTA_ING_PEA_F_DISC_ENF', 'OFERTA_CUID_EXT_PEA_F_CAPAC_DISC_ENF',
    'OFERTA_CUID_EXT_PEA_F_0A17', 'OFERTA_HRS_CUID_PEA_F_0A17',
    'OFERTA_ING_PEA_F_0A17',
    'OFERTA_CUID_EXT_PEA_F_60+', 'OFERTA_HRS_CUID_PEA_F_60+',
    'OFERTA_ING_PEA_F_60+', 'OFERTA_CUID_EXT_PEA_F_CAPAC_60+',
    'OFERTA_DISP_PROF_PEA_F', 'OFERTA_DISP_CAP_PEA_F',
    
    # ==========================================
    # GRUPO PEA_M (Hombre Económicamente Activo)
    # ==========================================
    'PEA_M',
    'OFERTA_PEA_M_CACT', 'OFERTA_PEA_M_CACT_SS', 'OFERTA_ING_PEA_M',
    'OFERTA_PERIODO_ING_PEA_M', 'OFERTA_ING_DIARIO_PEA_M', 'OFERTA_PEA_M_SACT',
    'OFERTA_CUID_EXT_PEA_M',
    'OFERTA_CUID_EXT_PEA_M_DISC_ENF', 'OFERTA_HRS_CUID_PEA_M_DISC_ENF',
    'OFERTA_ING_PEA_M_DISC_ENF', 'OFERTA_CUID_EXT_PEA_M_CAPAC_DISC_ENF',
    'OFERTA_CUID_EXT_PEA_M_0A17', 'OFERTA_HRS_CUID_PEA_M_0A17',
    'OFERTA_ING_PEA_M_0A17',
    'OFERTA_CUID_EXT_PEA_M_60+', 'OFERTA_HRS_CUID_PEA_M_60+',
    'OFERTA_ING_PEA_M_60+', 'OFERTA_CUID_EXT_PEA_M_CAPAC_60+',
    'OFERTA_DISP_PROF_PEA_M', 'OFERTA_DISP_CAP_PEA_M',
    
    # ==========================================
    # GRUPO PE_INAC_F (Mujer No Económicamente Activa)
    # ==========================================
    'PE_INAC_F',
    'OFERTA_PE_INAC_F_CACT', 'OFERTA_PE_INAC_F_CACT_SS', 'OFERTA_ING_PE_INAC_F',
    'OFERTA_PERIODO_ING_PE_INAC_F', 'OFERTA_ING_DIARIO_PE_INAC_F', 'OFERTA_PE_INAC_F_SACT',
    'OFERTA_CUID_EXT_PE_INAC_F',
    'OFERTA_CUID_EXT_PE_INAC_F_DISC_ENF', 'OFERTA_HRS_CUID_PE_INAC_F_DISC_ENF',
    'OFERTA_ING_PE_INAC_F_DISC_ENF', 'OFERTA_CUID_EXT_PE_INAC_F_CAPAC_DISC_ENF',
    'OFERTA_CUID_EXT_PE_INAC_F_0A17', 'OFERTA_HRS_CUID_PE_INAC_F_0A17',
    'OFERTA_ING_PE_INAC_F_0A17',
    'OFERTA_CUID_EXT_PE_INAC_F_60+', 'OFERTA_HRS_CUID_PE_INAC_F_60+',
    'OFERTA_ING_PE_INAC_F_60+', 'OFERTA_CUID_EXT_PE_INAC_F_CAPAC_60+',
    'OFERTA_DISP_PROF_PE_INAC_F', 'OFERTA_DISP_CAP_PE_INAC_F',
    
    # ==========================================
    # GRUPO PE_INAC_M (Hombre No Económicamente Activo)
    # ==========================================
    'PE_INAC_M',
    'OFERTA_PE_INAC_M_CACT', 'OFERTA_PE_INAC_M_CACT_SS', 'OFERTA_ING_PE_INAC_M',
    'OFERTA_PERIODO_ING_PE_INAC_M', 'OFERTA_ING_DIARIO_PE_INAC_M', 'OFERTA_PE_INAC_M_SACT',
    'OFERTA_CUID_EXT_PE_INAC_M',
    'OFERTA_CUID_EXT_PE_INAC_M_DISC_ENF', 'OFERTA_HRS_CUID_PE_INAC_M_DISC_ENF',
    'OFERTA_ING_PE_INAC_M_DISC_ENF', 'OFERTA_CUID_EXT_PE_INAC_M_CAPAC_DISC_ENF',
    'OFERTA_CUID_EXT_PE_INAC_M_0A17', 'OFERTA_HRS_CUID_PE_INAC_M_0A17',
    'OFERTA_ING_PE_INAC_M_0A17',
    'OFERTA_CUID_EXT_PE_INAC_M_60+', 'OFERTA_HRS_CUID_PE_INAC_M_60+',
    'OFERTA_ING_PE_INAC_M_60+', 'OFERTA_CUID_EXT_PE_INAC_M_CAPAC_60+',
    'OFERTA_DISP_PROF_PE_INAC_M', 'OFERTA_DISP_CAP_PE_INAC_M',
]

# Filtrar solo las columnas que existen en el DataFrame
orden_columnas = [col for col in orden_columnas if col in df.columns]

# Detectar columnas OFERTA_ que no estén en el orden (seguridad)
cols_oferta_restantes = [col for col in df.columns if col.startswith('OFERTA_') and col not in orden_columnas]
if cols_oferta_restantes:
    print(f"   ⚠️  Columnas OFERTA_ no incluidas en el orden: {cols_oferta_restantes}")
    orden_columnas.extend(cols_oferta_restantes)

# Agregar columnas _NUM y _TOP al final para trazabilidad (no en el orden principal)
cols_auxiliares = [col for col in df.columns if col.endswith('_NUM') or col.endswith('_TOP')]
cols_auxiliares = [c for c in cols_auxiliares if c not in orden_columnas]

orden_final = orden_columnas + cols_auxiliares

df_final = df[orden_final].copy()
print(f"✅ Columnas reordenadas: {len(orden_columnas)} columnas principales + {len(cols_auxiliares)} auxiliares")

# ==========================================
# 9. GUARDADO
# ==========================================
ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')

print(f"\n✅ Script completado!")
print(f"📊 Total de registros: {len(df_final):,}")
print(f"📊 Columnas generadas: {len(df_final.columns)}")
print(f"📂 Archivo guardado: {ARCHIVO_SALIDA}")

# ==========================================
# 10. VALIDACIÓN
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN")
print("="*60)

print(f"\n📋 Distribución por condición económica:")
print(f"   - PEA_F: {df_final['PEA_F'].sum():,}")
print(f"   - PEA_M: {df_final['PEA_M'].sum():,}")
print(f"   - PE_INAC_F: {df_final['PE_INAC_F'].sum():,}")
print(f"   - PE_INAC_M: {df_final['PE_INAC_M'].sum():,}")

print(f"\n📋 Población atendida (variables derivadas - SOLO REFERENCIA):")
print(f"   - Con discapacidad en hogar (PB_CDISC=1): {(df_final['PB_CDISC'] == '1').sum():,}")
print(f"   - 0-5 años en hogar (PB_C0005=1): {(df_final['PB_C0005'] == '1').sum():,}")
print(f"   - 6-17 años en hogar (PB_C0617=1): {(df_final['PB_C0617'] == '1').sum():,}")
print(f"   - 60+ años en hogar (PB_C60MA=1): {(df_final['PB_C60MA'] == '1').sum():,}")

print(f"\n📋 Cuidados en OTROS HOGARES (CORREGIDO - filtro P6_32_x):")
for suffix in ['PEA_F', 'PEA_M', 'PE_INAC_F', 'PE_INAC_M']:
    print(f"\n🔍 Grupo {suffix}:")
    print(f"   - Cuidan otros hogares: {df_final[f'OFERTA_CUID_EXT_{suffix}'].sum():,}")
    print(f"   - Cuidan discapacidad en otros: {df_final[f'OFERTA_CUID_EXT_{suffix}_DISC_ENF'].sum():,}")
    print(f"   - Cuidan 0-17 en otros: {df_final[f'OFERTA_CUID_EXT_{suffix}_0A17'].sum():,}")
    print(f"   - Cuidan 60+ en otros: {df_final[f'OFERTA_CUID_EXT_{suffix}_60+'].sum():,}")
    print(f"   - Dispuestos a profesionalizarse: {df_final[f'OFERTA_DISP_PROF_{suffix}'].sum():,}")

print(f"\n📋 Top-coded detectados (banderas _TOP):")
print(f"   - Ingresos top-coded (98000): {df_final['P5_11_TOP'].sum():,}")
print(f"   - Horas DISC top-coded (98): {df_final['P6_33_1_TOP'].sum():,}")
print(f"   - Horas 0-17 top-coded (98): {df_final['P6_33_2_TOP'].sum():,}")
print(f"   - Horas 60+ top-coded (98): {df_final['P6_33_3_TOP'].sum():,}")

if 'FAC_CUI' in df_final.columns:
    fac_cui = pd.to_numeric(df_final['FAC_CUI'], errors='coerce')
    print(f"\n📋 Factor de expansión:")
    print(f"   - FAC_CUI promedio: {fac_cui.mean():.2f}")
    print(f"   - Población estimada: {fac_cui.sum():,.0f}")

print("="*60)