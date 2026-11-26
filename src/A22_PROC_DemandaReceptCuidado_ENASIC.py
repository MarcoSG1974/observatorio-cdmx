import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)
# ==========================================
# 1. CONFIGURACIÓN Y RUTAS
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_TCSDEMPO = PROYECTO_ROOT / 'data' / 'raw' / 'TCSDEMPO.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '2_Demanda_Receptores_Cuidado_ENASIC_Proc.csv'

# ⚙️ PARÁMETRO DE EXPANSIÓN (Dormido por defecto)
APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENASIC 2024: Demanda/Receptores de Cuidado...")
print(f"📂 Entrada: {ARCHIVO_TCSDEMPO}")

if not ARCHIVO_TCSDEMPO.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_TCSDEMPO}")

# ==========================================
# 2. CARGA DE TABLA
# ==========================================
print("\n📂 Cargando tabla TCSDEMPO...")

cols_tcsdempo = [
    'LLAVEVIV', 'LLAVEHOG', 'LLAVESDE',
    'EDAD', 'SEXO',
    # Grupo 0-5 años
    'P4_16', 'P4_19', 'P4_20', 'P4_21', 'P4_22', 'P4_23', 'P4_24',
    'P4_25_1', 'P4_25_2', 'P4_25_3', 'P4_25_4', 'P4_25_5', 'P4_25_6',
    # Grupo 6-17 años
    'P4_27', 'P4_30', 'P4_31', 'P4_32', 'P4_33', 'P4_34', 'P4_39',
    'P4_40_1', 'P4_40_2', 'P4_40_3', 'P4_40_4', 'P4_40_5', 'P4_40_6', 'P4_40_7',
    # Grupo 60+ años
    'P4_42', 'P4_45', 'P4_46', 'P4_47', 'P4_48', 'P4_49', 'P4_54',
    'P4_55_1', 'P4_55_2', 'P4_55_3', 'P4_55_4', 'P4_55_5', 'P4_55_6', 'P4_55_7',
    # Grupo Discapacidad
    'P4_1', 'P4_4', 'P4_5', 'P4_6', 'P4_7', 'P4_12', 'P4_13',
    'P4_14_1', 'P4_14_2', 'P4_14_3', 'P4_14_4', 'P4_14_5', 'P4_14_6', 'P4_14_7',
    # Banderas de población
    'PN_CDISC', 'PN_C0005', 'PN_C0617', 'PN_C60MA'
]

try:
    df = pd.read_csv(ARCHIVO_TCSDEMPO, low_memory=False, dtype=str, usecols=cols_tcsdempo + ['FAC_HOG'])
    print(f"✅ TCSDEMPO cargado con FAC_HOG: {len(df):,} registros")
except ValueError:
    df = pd.read_csv(ARCHIVO_TCSDEMPO, low_memory=False, dtype=str, usecols=cols_tcsdempo)
    print(f"✅ TCSDEMPO cargado (sin FAC_HOG): {len(df):,} registros")

if 'FAC_HOG' in df.columns:
    df['FAC_HOG'] = pd.to_numeric(df['FAC_HOG'], errors='coerce').fillna(1)
    print(f"✅ FAC_HOG convertido a numérico (rango: {df['FAC_HOG'].min():.0f} - {df['FAC_HOG'].max():.0f})")

print(f"📊 Columnas cargadas: {len(df.columns)}")

# ==========================================
# 3. CONVERSIÓN NUMÉRICA Y MANEJO DE CÓDIGOS ESPECIALES
# ==========================================
print("\n🔧 Convirtiendo a numérico y manejando códigos especiales...")

# Edad numérica
df['EDAD_NUM'] = pd.to_numeric(df['EDAD'], errors='coerce').fillna(0).astype(int)

# Conversión segura de PN_CDISC → PCON_DISC (bandera binaria)
df['PCON_DISC'] = 0
if 'PN_CDISC' in df.columns:
    df.loc[df['PN_CDISC'] == '1', 'PCON_DISC'] = 1

print(f"   🔍 PCON_DISC dtype: {df['PCON_DISC'].dtype}")
print(f"   🔍 PCON_DISC valores únicos: {df['PCON_DISC'].unique()}")
print(f"   ✅ PCON_DISC = 1: {df['PCON_DISC'].sum():,} personas")
print(f"   ✅ PCON_DISC = 0: {(df['PCON_DISC'] == 0).sum():,} personas")

assert df['PCON_DISC'].sum() <= len(df), "❌ ERROR: Más discapacitados que registros totales"

# ==========================================
# 3.1 DICCIONARIO DE CÓDIGOS ESPECIALES PARA A12
# ==========================================
DICCIONARIO_CODIGOS_A12 = {
    # Pagos semanales (top-code: 99999)
    'P4_22': {'top_code': 99999, 'na_codes': ['99888', 'b', ''], 'min_valido': 50, 'max_valido': 3000},
    'P4_33': {'top_code': 99999, 'na_codes': ['99888', 'b', ''], 'min_valido': 100, 'max_valido': 1500},
    'P4_48': {'top_code': 99999, 'na_codes': ['99888', 'b', ''], 'min_valido': 50, 'max_valido': 1300},
    'P4_7': {'top_code': 99999, 'na_codes': ['99888', 'b', ''], 'min_valido': 150, 'max_valido': 5000},
    # Horas de cuidado (top-code: 98)
    'P4_23': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 24},
    'P4_34': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 24},
    'P4_49': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 24},
    'P4_12': {'top_code': 98, 'na_codes': ['b', ''], 'min_valido': 1, 'max_valido': 24},
}

def procesar_con_flag(df, col, top_code, na_codes, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NA donde aplica)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    """
    # Convertir a numérico
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear bandera de top-code ANTES de nulificar NA
    flag_col = f"{col}_TOP"
    df[flag_col] = (val == top_code).astype(int)
    
    # Forzar NaN en códigos NA
    for codigo in na_codes:
        if codigo == '':
            val = val.where(df[col].astype(str).str.strip() != '', np.nan)
            df.loc[df[col].astype(str).str.strip() == '', flag_col] = 0
        else:
            val = val.where(df[col].astype(str) != str(codigo), np.nan)
            df.loc[df[col].astype(str) == str(codigo), flag_col] = 0
    
    # Validar rango
    if min_valido is not None and max_valido is not None:
        fuera_rango = (val < min_valido) | (val > max_valido)
        fuera_rango = fuera_rango & (val != top_code)
        val = val.where(~fuera_rango, 0)
        df.loc[fuera_rango, flag_col] = 0
    
    # Asignar columna numérica
    num_col = f"{col}_NUM"
    df[num_col] = val
    
    return df

# ==========================================
# 3.2 APLICAR CONVERSIÓN A VARIABLES DE A12
# ==========================================
for col, config in DICCIONARIO_CODIGOS_A12.items():
    df = procesar_con_flag(
        df, col,
        top_code=config['top_code'],
        na_codes=config['na_codes'],
        min_valido=config.get('min_valido'),
        max_valido=config.get('max_valido')
    )

# Resumen de top-coded detectados
print(f"   📊 Pagos top-coded (99999):")
for col in ['P4_22', 'P4_33', 'P4_48', 'P4_7']:
    print(f"      - {col}: {df[f'{col}_TOP'].sum():,}")
print(f"   📊 Horas top-coded (98):")
for col in ['P4_23', 'P4_34', 'P4_49', 'P4_12']:
    print(f"      - {col}: {df[f'{col}_TOP'].sum():,}")

print("✅ Conversión y manejo de códigos completada")

# ==========================================
# 4. FUNCIÓN MAESTRA (ACTUALIZADA CON _NUM)
# ==========================================
def procesar_grupo_demanda(df, suffix, edad_mask, p_hogar, p_externo, p_parentesco,
                           p_pago_monto, p_horas, p_nec_insat, p_fuentes,
                           rango_pago, rango_horas,
                           codigos_pariente, codigos_trab_dom, codigos_enf, codigos_sin_par,
                           codigos_no_esp,
                           nombres_fuentes):
    """
    Procesa la demanda para un grupo específico.
    AHORA USA columnas _NUM para pagos y horas.
    """
    print(f"   📊 Procesando grupo: {suffix}...")
    
    # 1. Filtros Base
    df[f'DEM_{suffix}_CUID_MIX'] = np.where(
        edad_mask & (df[p_hogar] == '1') & (df[p_externo] == '1'), 1, 0
    )
    df[f'DEM_{suffix}_CUID_EXT'] = np.where(
        edad_mask & (df[p_hogar] != '1') & (df[p_externo] == '1'), 1, 0
    )
    
    # Bandera Maestra para Dashboard
    df[f'DEM_{suffix}_RECIBE_CUID'] = np.where(
        (df[f'DEM_{suffix}_CUID_MIX'] == 1) | (df[f'DEM_{suffix}_CUID_EXT'] == 1), 1, 0
    )
    
    mask_mix = df[f'DEM_{suffix}_CUID_MIX'] == 1
    mask_ext = df[f'DEM_{suffix}_CUID_EXT'] == 1
    
    # 2. Parentesco MIXTO
    df[f'DEM_{suffix}_MIX_PAR'] = np.where(mask_mix & df[p_parentesco].isin(codigos_pariente), 1, 0)
    df[f'DEM_{suffix}_MIX_TRAB_DOM'] = np.where(mask_mix & df[p_parentesco].isin(codigos_trab_dom), 1, 0)
    df[f'DEM_{suffix}_MIX_ENF'] = np.where(mask_mix & df[p_parentesco].isin(codigos_enf), 1, 0)
    df[f'DEM_{suffix}_MIX_SIN_PAR'] = np.where(mask_mix & df[p_parentesco].isin(codigos_sin_par), 1, 0)
    
    # 3. Parentesco EXTERNO
    df[f'DEM_{suffix}_EXT_PAR'] = np.where(mask_ext & df[p_parentesco].isin(codigos_pariente), 1, 0)
    df[f'DEM_{suffix}_EXT_TRAB_DOM'] = np.where(mask_ext & df[p_parentesco].isin(codigos_trab_dom), 1, 0)
    df[f'DEM_{suffix}_EXT_ENF'] = np.where(mask_ext & df[p_parentesco].isin(codigos_enf), 1, 0)
    df[f'DEM_{suffix}_EXT_SIN_PAR'] = np.where(mask_ext & df[p_parentesco].isin(codigos_sin_par), 1, 0)
    
    # 4. NO_ESP: solo si la pregunta tiene código 99
    if codigos_no_esp is not None:
        df[f'DEM_{suffix}_MIX_NO_ESP'] = np.where(mask_mix & df[p_parentesco].isin(codigos_no_esp), 1, 0)
        df[f'DEM_{suffix}_EXT_NO_ESP'] = np.where(mask_ext & df[p_parentesco].isin(codigos_no_esp), 1, 0)
    
    # 5. Pago Semanal (USANDO _NUM)
    def extraer_pago(col_num):
        val = df[col_num].fillna(0)
        return np.where((val >= rango_pago[0]) & (val <= rango_pago[1]), val, 0)
    
    p_pago_num = f"{p_pago_monto}_NUM"
    df[f'DEM_{suffix}_PAGO_SEM_MIX'] = np.where(mask_mix, extraer_pago(p_pago_num), 0)
    df[f'DEM_{suffix}_PAGO_SEM_EXT'] = np.where(mask_ext, extraer_pago(p_pago_num), 0)
    
    # 6. Horas Solo (USANDO _NUM)
    if p_horas is not None:
        def extraer_horas(col_num):
            val = df[col_num].fillna(0)
            return np.where((val >= rango_horas[0]) & (val <= rango_horas[1]), val, 0)
        
        p_horas_num = f"{p_horas}_NUM"
        df[f'DEM_{suffix}_HRS_SOLO_MIX'] = np.where(mask_mix, extraer_horas(p_horas_num), 0)
        df[f'DEM_{suffix}_HRS_SOLO_EXT'] = np.where(mask_ext, extraer_horas(p_horas_num), 0)
    else:
        df[f'DEM_{suffix}_HRS_SOLO_MIX'] = 0
        df[f'DEM_{suffix}_HRS_SOLO_EXT'] = 0
    
    # 7. Necesidad Insatisfecha
    df[f'DEM_{suffix}_NEC_INSAT_MIX'] = np.where(mask_mix & (df[p_nec_insat] == '1'), 1, 0)
    df[f'DEM_{suffix}_NEC_INSAT_EXT'] = np.where(mask_ext & (df[p_nec_insat] == '1'), 1, 0)
    
    # 8. Fuentes Complementarias
    for i, col_fuente in enumerate(p_fuentes):
        if i < len(nombres_fuentes):
            nombre = nombres_fuentes[i]
            df[f'DEM_{suffix}_NEC_{nombre}_MIX'] = np.where(
                (df[f'DEM_{suffix}_NEC_INSAT_MIX'] == 1) & (df[col_fuente] == '1'), 1, 0
            )
            df[f'DEM_{suffix}_NEC_{nombre}_EXT'] = np.where(
                (df[f'DEM_{suffix}_NEC_INSAT_EXT'] == 1) & (df[col_fuente] == '1'), 1, 0
            )

# ==========================================
# 5. EJECUCIÓN POR GRUPO
# ==========================================
print("\n🚀 Aplicando función maestra a los 4 grupos...")

codigos_no_esp = ['99', 99]

# GRUPO 1: 0-5 años
procesar_grupo_demanda(
    df, suffix='0A5',
    edad_mask=(df['PN_C0005'] == '1'),
    p_hogar='P4_16', p_externo='P4_19', p_parentesco='P4_20',
    p_pago_monto='P4_22', p_horas='P4_23', p_nec_insat='P4_24',
    p_fuentes=['P4_25_1', 'P4_25_2', 'P4_25_3', 'P4_25_4', 'P4_25_5', 'P4_25_6'],
    rango_pago=(50, 3000), rango_horas=(1, 24),
    codigos_pariente=['01','02','03','04','05','06','07','10','11'],
    codigos_trab_dom=['08'], codigos_enf=['09'], codigos_sin_par=['12','13'],
    codigos_no_esp=codigos_no_esp,
    nombres_fuentes=['NINERA', 'ESTANCIA', 'VECINAS', 'FAMILIARES', 'INT_HOG', 'ACTIVIDADES']
)

# GRUPO 2: 6-17 años
procesar_grupo_demanda(
    df, suffix='6A17',
    edad_mask=(df['PN_C0617'] == '1'),
    p_hogar='P4_27', p_externo='P4_30', p_parentesco='P4_31',
    p_pago_monto='P4_33', p_horas='P4_34', p_nec_insat='P4_39',
    p_fuentes=['P4_40_1', 'P4_40_2', 'P4_40_3', 'P4_40_4', 'P4_40_5', 'P4_40_6', 'P4_40_7'],
    rango_pago=(100, 1500), rango_horas=(1, 24),
    codigos_pariente=['01','02','03','04','05','06','07','10','11'],
    codigos_trab_dom=['08'], codigos_enf=['09'], codigos_sin_par=['12','13'],
    codigos_no_esp=codigos_no_esp,
    nombres_fuentes=['NINERA', 'FAMILIARES', 'VECINAS', 'ESCUELA_EXT', 'CLUB_TAREAS', 'INT_HOG', 'EXTRACURRICULAR']
)

# GRUPO 3: 60+ años
procesar_grupo_demanda(
    df, suffix='60',
    edad_mask=(df['PN_C60MA'] == '1'),
    p_hogar='P4_42', p_externo='P4_45', p_parentesco='P4_46',
    p_pago_monto='P4_48', p_horas='P4_49', p_nec_insat='P4_54',
    p_fuentes=['P4_55_1', 'P4_55_2', 'P4_55_3', 'P4_55_4', 'P4_55_5', 'P4_55_6', 'P4_55_7'],
    rango_pago=(50, 1300), rango_horas=(1, 24),
    codigos_pariente=['01','02','03','04','05','06','07','08','09','12','13'],
    codigos_trab_dom=['10'], codigos_enf=['11'], codigos_sin_par=['14','15'],
    codigos_no_esp=None,
    nombres_fuentes=['CLUB_TALLER', 'ENFERMERIA', 'RESIDENCIA_DIA', 'VECINAS_FAM', 'INT_HOG', 'RESIDENCIA_PERM', 'COMPANIA']
)

# GRUPO 4: Discapacidad
procesar_grupo_demanda(
    df, suffix='DISC',
    edad_mask=(df['PCON_DISC'] == 1),
    p_hogar='P4_1', p_externo='P4_4', p_parentesco='P4_5',
    p_pago_monto='P4_7', p_horas='P4_12', p_nec_insat='P4_13',
    p_fuentes=['P4_14_1', 'P4_14_2', 'P4_14_3', 'P4_14_4', 'P4_14_5', 'P4_14_6', 'P4_14_7'],
    rango_pago=(150, 5000), rango_horas=(1, 24),
    codigos_pariente=['01','02','03','04','05','06','07','08','09','12','13'],
    codigos_trab_dom=['10'], codigos_enf=['11'], codigos_sin_par=['14','15'],
    codigos_no_esp=None,
    nombres_fuentes=['ENFERMERIA', 'ESCUELA_ESPECIAL', 'VECINAS_FAM', 'FAMILIARES', 'INT_HOG', 'RESIDENCIA_PERM', 'RESIDENCIA_DIA']
)

# Defragmentar
df = df.copy()
print("✅ DataFrame defragmentado")
print("✅ Procesamiento de grupos completado")

# ==========================================
# 6. RENOMBRADO A LENGUAJE INCLUSIVO
# ==========================================
print("\n🔄 Aplicando lenguaje inclusivo a mnemónicos...")

rename_map = {
    # Grupo 0A5
    'DEM_0A5_HRS_SOLO_MIX': 'DEM_0A5_HRS_SOLA(O)_MIX',
    'DEM_0A5_NEC_NINERA_MIX': 'DEM_0A5_NEC_NINERA(O)_MIX',
    'DEM_0A5_NEC_VECINAS_MIX': 'DEM_0A5_NEC_VECINAS(OS)_MIX',
    'DEM_0A5_HRS_SOLO_EXT': 'DEM_0A5_HRS_SOLA(O)_EXT',
    'DEM_0A5_NEC_NINERA_EXT': 'DEM_0A5_NEC_NINERA(O)_EXT',
    'DEM_0A5_NEC_VECINAS_EXT': 'DEM_0A5_NEC_VECINAS(OS)_EXT',
    
    # Grupo 6A17
    'DEM_6A17_HRS_SOLO_MIX': 'DEM_6A17_HRS_SOLA(O)_MIX',
    'DEM_6A17_NEC_NINERA_MIX': 'DEM_6A17_NEC_NINERA(O)_MIX',
    'DEM_6A17_NEC_VECINAS_MIX': 'DEM_6A17_NEC_VECINAS(OS)_MIX',
    'DEM_6A17_HRS_SOLO_EXT': 'DEM_6A17_HRS_SOLA(O)_EXT',
    'DEM_6A17_NEC_NINERA_EXT': 'DEM_6A17_NEC_NINERA(O)_EXT',
    'DEM_6A17_NEC_VECINAS_EXT': 'DEM_6A17_NEC_VECINAS(OS)_EXT',
    
    # Grupo 60
    'DEM_60_HRS_SOLO_MIX': 'DEM_60_HRS_SOLA(O)_MIX',
    'DEM_60_NEC_ENFERMERIA_MIX': 'DEM_60_NEC_ENF_MIX',
    'DEM_60_NEC_VECINAS_FAM_MIX': 'DEM_60_NEC_VECINAS(OS)_FAM_MIX',
    'DEM_60_HRS_SOLO_EXT': 'DEM_60_HRS_SOLA(O)_EXT',
    'DEM_60_NEC_ENFERMERIA_EXT': 'DEM_60_NEC_ENF_EXT',
    'DEM_60_NEC_VECINAS_FAM_EXT': 'DEM_60_NEC_VECINAS(OS)_FAM_EXT',
    
    # Grupo DISC → PN_CDISC
    'DEM_DISC_RECIBE_CUID': 'DEM_PN_CDISC_RECIBE_CUID',
    'DEM_DISC_CUID_MIX': 'DEM_PN_CDISC_CUID_MIX',
    'DEM_DISC_MIX_PAR': 'DEM_PN_CDISC_MIX_PAR',
    'DEM_DISC_MIX_TRAB_DOM': 'DEM_PN_CDISC_MIX_TRAB_DOM',
    'DEM_DISC_MIX_ENF': 'DEM_PN_CDISC_MIX_ENF',
    'DEM_DISC_MIX_SIN_PAR': 'DEM_PN_CDISC_MIX_SIN_PAR',
    'DEM_DISC_PAGO_SEM_MIX': 'DEM_PN_CDISC_PAGO_SEM_MIX',
    'DEM_DISC_HRS_SOLO_MIX': 'DEM_PN_CDISC_HRS_SOLA(O)_MIX',
    'DEM_DISC_NEC_INSAT_MIX': 'DEM_PN_CDISC_NEC_INSAT_MIX',
    'DEM_DISC_NEC_ENFERMERIA_MIX': 'DEM_PN_CDISC_NEC_ENF_MIX',
    'DEM_DISC_NEC_ESCUELA_ESPECIAL_MIX': 'DEM_PN_CDISC_NEC_ESCUELA_ESPECIAL_MIX',
    'DEM_DISC_NEC_VECINAS_FAM_MIX': 'DEM_PN_CDISC_NEC_VECINAS(OS)_AMIST_MIX',
    'DEM_DISC_NEC_FAMILIARES_MIX': 'DEM_PN_CDISC_NEC_FAM_MIX',
    'DEM_DISC_NEC_INT_HOG_MIX': 'DEM_PN_CDISC_NEC_INT_HOG_MIX',
    'DEM_DISC_NEC_RESIDENCIA_PERM_MIX': 'DEM_PN_CDISC_NEC_RESIDENCIA_PERM_MIX',
    'DEM_DISC_NEC_RESIDENCIA_DIA_MIX': 'DEM_PN_CDISC_NEC_RESIDENCIA_DIA_MIX',
    'DEM_DISC_CUID_EXT': 'DEM_PN_CDISC_CUID_EXT',
    'DEM_DISC_EXT_PAR': 'DEM_PN_CDISC_EXT_PAR',
    'DEM_DISC_EXT_TRAB_DOM': 'DEM_PN_CDISC_EXT_TRAB_DOM',
    'DEM_DISC_EXT_ENF': 'DEM_PN_CDISC_EXT_ENF',
    'DEM_DISC_EXT_SIN_PAR': 'DEM_PN_CDISC_EXT_SIN_PAR',
    'DEM_DISC_PAGO_SEM_EXT': 'DEM_PN_CDISC_PAGO_SEM_EXT',
    'DEM_DISC_HRS_SOLO_EXT': 'DEM_PN_CDISC_HRS_SOLA(O)_EXT',
    'DEM_DISC_NEC_INSAT_EXT': 'DEM_PN_CDISC_NEC_INSAT_EXT',
    'DEM_DISC_NEC_ENFERMERIA_EXT': 'DEM_PN_CDISC_NEC_ENF_EXT',
    'DEM_DISC_NEC_ESCUELA_ESPECIAL_EXT': 'DEM_PN_CDISC_NEC_ESCUELA_ESPECIAL_EXT',
    'DEM_DISC_NEC_VECINAS_FAM_EXT': 'DEM_PN_CDISC_NEC_VECINAS(OS)_AMIST_EXT',
    'DEM_DISC_NEC_FAMILIARES_EXT': 'DEM_PN_CDISC_NEC_FAM_EXT',
    'DEM_DISC_NEC_INT_HOG_EXT': 'DEM_PN_CDISC_NEC_INT_HOG_EXT',
    'DEM_DISC_NEC_RESIDENCIA_PERM_EXT': 'DEM_PN_CDISC_NEC_RESIDENCIA_PERM_EXT',
    'DEM_DISC_NEC_RESIDENCIA_DIA_EXT': 'DEM_PN_CDISC_NEC_RESIDENCIA_DIA_EXT',
}

rename_map_aplicado = {k: v for k, v in rename_map.items() if k in df.columns}
df.rename(columns=rename_map_aplicado, inplace=True)
print(f"✅ Renombradas {len(rename_map_aplicado)} columnas a lenguaje inclusivo")

# ==========================================
# 7. BLOQUE UNIVERSAL DE EXPANSIÓN
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    
    factor_col = None
    for col_name in ['FAC_HOG', 'FAC_PER', 'FAC_VIV']:
        if col_name in df.columns:
            factor_col = col_name
            break
    
    if not factor_col:
        raise ValueError("❌ Error: No se encontró factor de expansión.")
    
    df[factor_col] = pd.to_numeric(df[factor_col], errors='coerce').fillna(1)
    
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', 'LLAVESDE', factor_col]
    cols_a_expandir = [col for col in df.columns if col not in llaves_y_factores]
    
    for col in cols_a_expandir:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0) * df[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}'")
    print(f"   📊 Total estimado: {df[factor_col].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 8. REORDENAMIENTO DE COLUMNAS (CON _NUM Y _TOP AL FINAL)
# ==========================================
print("\n💾 Reordenando columnas finales...")

orden_columnas = [
    'LLAVEVIV', 'LLAVEHOG', 'LLAVESDE',
]
if 'FAC_HOG' in df.columns:
    orden_columnas.append('FAC_HOG')
orden_columnas += ['EDAD_NUM', 'SEXO', 'PCON_DISC']

# GRUPO 0A5
orden_columnas.append('PN_C0005')
orden_columnas += [
    'DEM_0A5_RECIBE_CUID',
    'DEM_0A5_CUID_MIX', 'DEM_0A5_MIX_PAR', 'DEM_0A5_MIX_TRAB_DOM', 'DEM_0A5_MIX_ENF',
    'DEM_0A5_MIX_SIN_PAR', 'DEM_0A5_MIX_NO_ESP', 'DEM_0A5_PAGO_SEM_MIX', 'DEM_0A5_HRS_SOLA(O)_MIX',
    'DEM_0A5_NEC_INSAT_MIX', 'DEM_0A5_NEC_NINERA(O)_MIX', 'DEM_0A5_NEC_ESTANCIA_MIX',
    'DEM_0A5_NEC_VECINAS(OS)_MIX', 'DEM_0A5_NEC_FAMILIARES_MIX', 'DEM_0A5_NEC_INT_HOG_MIX',
    'DEM_0A5_NEC_ACTIVIDADES_MIX',
    'DEM_0A5_CUID_EXT', 'DEM_0A5_EXT_PAR', 'DEM_0A5_EXT_TRAB_DOM', 'DEM_0A5_EXT_ENF',
    'DEM_0A5_EXT_SIN_PAR', 'DEM_0A5_EXT_NO_ESP', 'DEM_0A5_PAGO_SEM_EXT', 'DEM_0A5_HRS_SOLA(O)_EXT',
    'DEM_0A5_NEC_INSAT_EXT', 'DEM_0A5_NEC_NINERA(O)_EXT', 'DEM_0A5_NEC_ESTANCIA_EXT',
    'DEM_0A5_NEC_VECINAS(OS)_EXT', 'DEM_0A5_NEC_FAMILIARES_EXT', 'DEM_0A5_NEC_INT_HOG_EXT',
    'DEM_0A5_NEC_ACTIVIDADES_EXT',
]

# GRUPO 6A17
orden_columnas.append('PN_C0617')
orden_columnas += [
    'DEM_6A17_RECIBE_CUID',
    'DEM_6A17_CUID_MIX', 'DEM_6A17_MIX_PAR', 'DEM_6A17_MIX_TRAB_DOM', 'DEM_6A17_MIX_ENF',
    'DEM_6A17_MIX_SIN_PAR', 'DEM_6A17_MIX_NO_ESP', 'DEM_6A17_PAGO_SEM_MIX', 'DEM_6A17_HRS_SOLA(O)_MIX',
    'DEM_6A17_NEC_INSAT_MIX', 'DEM_6A17_NEC_NINERA(O)_MIX', 'DEM_6A17_NEC_FAMILIARES_MIX',
    'DEM_6A17_NEC_VECINAS(OS)_MIX', 'DEM_6A17_NEC_ESCUELA_EXT_MIX', 'DEM_6A17_NEC_CLUB_TAREAS_MIX',
    'DEM_6A17_NEC_INT_HOG_MIX', 'DEM_6A17_NEC_EXTRACURRICULAR_MIX',
    'DEM_6A17_CUID_EXT', 'DEM_6A17_EXT_PAR', 'DEM_6A17_EXT_TRAB_DOM', 'DEM_6A17_EXT_ENF',
    'DEM_6A17_EXT_SIN_PAR', 'DEM_6A17_EXT_NO_ESP', 'DEM_6A17_PAGO_SEM_EXT', 'DEM_6A17_HRS_SOLA(O)_EXT',
    'DEM_6A17_NEC_INSAT_EXT', 'DEM_6A17_NEC_NINERA(O)_EXT', 'DEM_6A17_NEC_FAMILIARES_EXT',
    'DEM_6A17_NEC_VECINAS(OS)_EXT', 'DEM_6A17_NEC_ESCUELA_EXT_EXT', 'DEM_6A17_NEC_CLUB_TAREAS_EXT',
    'DEM_6A17_NEC_INT_HOG_EXT', 'DEM_6A17_NEC_EXTRACURRICULAR_EXT',
]

# GRUPO 60
orden_columnas.append('PN_C60MA')
orden_columnas += [
    'DEM_60_RECIBE_CUID',
    'DEM_60_CUID_MIX', 'DEM_60_MIX_PAR', 'DEM_60_MIX_TRAB_DOM', 'DEM_60_MIX_ENF',
    'DEM_60_MIX_SIN_PAR', 'DEM_60_PAGO_SEM_MIX', 'DEM_60_HRS_SOLA(O)_MIX',
    'DEM_60_NEC_INSAT_MIX', 'DEM_60_NEC_CLUB_TALLER_MIX', 'DEM_60_NEC_ENF_MIX',
    'DEM_60_NEC_RESIDENCIA_DIA_MIX', 'DEM_60_NEC_VECINAS(OS)_FAM_MIX', 'DEM_60_NEC_INT_HOG_MIX',
    'DEM_60_NEC_RESIDENCIA_PERM_MIX', 'DEM_60_NEC_COMPANIA_MIX',
    'DEM_60_CUID_EXT', 'DEM_60_EXT_PAR', 'DEM_60_EXT_TRAB_DOM', 'DEM_60_EXT_ENF',
    'DEM_60_EXT_SIN_PAR', 'DEM_60_PAGO_SEM_EXT', 'DEM_60_HRS_SOLA(O)_EXT',
    'DEM_60_NEC_INSAT_EXT', 'DEM_60_NEC_CLUB_TALLER_EXT', 'DEM_60_NEC_ENF_EXT',
    'DEM_60_NEC_RESIDENCIA_DIA_EXT', 'DEM_60_NEC_VECINAS(OS)_FAM_EXT', 'DEM_60_NEC_INT_HOG_EXT',
    'DEM_60_NEC_RESIDENCIA_PERM_EXT', 'DEM_60_NEC_COMPANIA_EXT',
]

# GRUPO PN_CDISC
orden_columnas.append('PCON_DISC')
orden_columnas += [
    'DEM_PN_CDISC_RECIBE_CUID',
    'DEM_PN_CDISC_CUID_MIX', 'DEM_PN_CDISC_MIX_PAR', 'DEM_PN_CDISC_MIX_TRAB_DOM',
    'DEM_PN_CDISC_MIX_ENF', 'DEM_PN_CDISC_MIX_SIN_PAR',
    'DEM_PN_CDISC_PAGO_SEM_MIX', 'DEM_PN_CDISC_HRS_SOLA(O)_MIX', 'DEM_PN_CDISC_NEC_INSAT_MIX',
    'DEM_PN_CDISC_NEC_ENF_MIX', 'DEM_PN_CDISC_NEC_ESCUELA_ESPECIAL_MIX',
    'DEM_PN_CDISC_NEC_VECINAS(OS)_AMIST_MIX', 'DEM_PN_CDISC_NEC_FAM_MIX',
    'DEM_PN_CDISC_NEC_INT_HOG_MIX', 'DEM_PN_CDISC_NEC_RESIDENCIA_PERM_MIX',
    'DEM_PN_CDISC_NEC_RESIDENCIA_DIA_MIX',
    'DEM_PN_CDISC_CUID_EXT', 'DEM_PN_CDISC_EXT_PAR', 'DEM_PN_CDISC_EXT_TRAB_DOM',
    'DEM_PN_CDISC_EXT_ENF', 'DEM_PN_CDISC_EXT_SIN_PAR',
    'DEM_PN_CDISC_PAGO_SEM_EXT', 'DEM_PN_CDISC_HRS_SOLA(O)_EXT', 'DEM_PN_CDISC_NEC_INSAT_EXT',
    'DEM_PN_CDISC_NEC_ENF_EXT', 'DEM_PN_CDISC_NEC_ESCUELA_ESPECIAL_EXT',
    'DEM_PN_CDISC_NEC_VECINAS(OS)_AMIST_EXT', 'DEM_PN_CDISC_NEC_FAM_EXT',
    'DEM_PN_CDISC_NEC_INT_HOG_EXT', 'DEM_PN_CDISC_NEC_RESIDENCIA_PERM_EXT',
    'DEM_PN_CDISC_NEC_RESIDENCIA_DIA_EXT',
]

# Filtrar solo las columnas que existen
orden_columnas = [col for col in orden_columnas if col in df.columns]

# Detectar columnas DEM_ restantes
cols_demanda_restantes = [col for col in df.columns if col.startswith('DEM_') and col not in orden_columnas]
if cols_demanda_restantes:
    print(f"   ⚠️  Columnas DEM_ no incluidas: {cols_demanda_restantes}")
    orden_columnas.extend(cols_demanda_restantes)

# Agregar columnas _NUM y _TOP al final
cols_auxiliares = [col for col in df.columns if col.endswith('_NUM') or col.endswith('_TOP')]
cols_auxiliares = [c for c in cols_auxiliares if c not in orden_columnas]

orden_final = orden_columnas + cols_auxiliares

df_final = df[orden_final].copy()
print(f"✅ Columnas reordenadas: {len(orden_columnas)} principales + {len(cols_auxiliares)} auxiliares")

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
# 10. VALIDACIÓN (CORREGIDA Y ROBUSTA)
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN NACIONAL")
print("="*60)

print(f"\n🔍 Total de registros: {len(df_final):,} personas")
print(f"🔍 Total de columnas: {len(df_final.columns)}")

if APLICAR_EXPANSION:
    # MODO EXPANDIDO: Las banderas ya son población estimada
    print(f"\n📋 Población estimada (banderas expandidas):")
    
    # Función auxiliar segura para sumar columnas
    def sumar_columna_segura(df, col_name):
        """Suma una columna de manera segura, manejando Series y DataFrames"""
        try:
            if col_name not in df.columns:
                print(f"   ⚠️  Columna {col_name} no encontrada")
                return 0
            
            # Forzar acceso como Serie (evita el error de DataFrame)
            col = df.loc[:, col_name]
            
            # Si por alguna razón sigue siendo DataFrame, tomar la primera columna
            if isinstance(col, pd.DataFrame):
                col = col.iloc[:, 0]
            
            # Convertir a numérico (maneja strings y números)
            valores = pd.to_numeric(col, errors='coerce')
            
            # Sumar, tratando NaN como 0
            total = valores.fillna(0).sum()
            return total
        except Exception as e:
            print(f"   ⚠️  Error al procesar {col_name}: {e}")
            # Último recurso: acceso directo
            try:
                return float(df[col_name].sum())
            except:
                return 0
    
    # Sumar banderas de población
    # PN_C*: son strings '1'/'2' expandidos a float
    pn_0a5 = sumar_columna_segura(df_final, 'PN_C0005')
    pn_6a17 = sumar_columna_segura(df_final, 'PN_C0617')
    pn_60mas = sumar_columna_segura(df_final, 'PN_C60MA')
    
    # PCON_DISC: es numérica binaria (0/1) expandida a float
    pcon_disc = sumar_columna_segura(df_final, 'PCON_DISC')
    
    print(f"   - 0-5 años que necesitan cuidados: {pn_0a5:,.0f}")
    print(f"   - 6-17 años que necesitan cuidados: {pn_6a17:,.0f}")
    print(f"   - 60+ años que necesitan cuidados: {pn_60mas:,.0f}")
    print(f"   - Con discapacidad: {pcon_disc:,.0f}")
else:
    # MODO VALIDACIÓN: Las banderas son binarias (0/1)
    print(f"\n📋 Distribución por grupo (banderas oficiales ENASIC):")
    
    def contar_bandera_segura(df, col_name, valor='1'):
        """Cuenta registros donde la columna tiene un valor específico"""
        try:
            if col_name not in df.columns:
                print(f"   ⚠️  Columna {col_name} no encontrada")
                return 0
            return (df[col_name] == valor).sum()
        except Exception as e:
            print(f"   ⚠️  Error al procesar {col_name}: {e}")
            return 0
    
    print(f"   - 0-5 años (PN_C0005=1): {contar_bandera_segura(df_final, 'PN_C0005'):,}")
    print(f"   - 6-17 años (PN_C0617=1): {contar_bandera_segura(df_final, 'PN_C0617'):,}")
    print(f"   - 60+ años (PN_C60MA=1): {contar_bandera_segura(df_final, 'PN_C60MA'):,}")
    print(f"   - Con discapacidad (PCON_DISC=1): {contar_bandera_segura(df_final, 'PCON_DISC', valor=1):,}")

# Validación de grupos DEM_* (funciona en ambos modos)
print(f"\n📋 Distribución de cuidado por grupo:")
grupos_validar = ['0A5', '6A17', '60']

# Verificar si existe PN_CDISC o DISC
if 'DEM_PN_CDISC_RECIBE_CUID' in df_final.columns:
    grupos_validar.append('PN_CDISC')
elif 'DEM_DISC_RECIBE_CUID' in df_final.columns:
    grupos_validar.append('DISC')

for suffix in grupos_validar:
    print(f"\n{'─'*50}")
    print(f"🔍 Grupo {suffix}:")
    
    col_mix = f'DEM_{suffix}_CUID_MIX'
    col_ext = f'DEM_{suffix}_CUID_EXT'
    col_total = f'DEM_{suffix}_RECIBE_CUID'
    
    mix = sumar_columna_segura(df_final, col_mix) if APLICAR_EXPANSION else contar_bandera_segura(df_final, col_mix, valor=1)
    ext = sumar_columna_segura(df_final, col_ext) if APLICAR_EXPANSION else contar_bandera_segura(df_final, col_ext, valor=1)
    total = sumar_columna_segura(df_final, col_total) if APLICAR_EXPANSION else contar_bandera_segura(df_final, col_total, valor=1)
    
    print(f"   - Cuidado mixto: {mix:,.0f}")
    print(f"   - Cuidado externo: {ext:,.0f}")
    print(f"   - Total con cuidado: {total:,.0f}")

print(f"\n📋 Top-coded detectados (banderas _TOP):")
for col in ['P4_22', 'P4_33', 'P4_48', 'P4_7']:
    top_col = f'{col}_TOP'
    if top_col in df_final.columns:
        print(f"   - {col} (pagos): {sumar_columna_segura(df_final, top_col):,.0f}")
for col in ['P4_23', 'P4_34', 'P4_49', 'P4_12']:
    top_col = f'{col}_TOP'
    if top_col in df_final.columns:
        print(f"   - {col} (horas): {sumar_columna_segura(df_final, top_col):,.0f}")

if 'FAC_HOG' in df_final.columns:
    fac_hog = pd.to_numeric(df_final['FAC_HOG'], errors='coerce')
    print(f"\n📋 Factor de expansión:")
    print(f"   - FAC_HOG promedio: {fac_hog.mean():.2f}")
    print(f"   - Población estimada: {fac_hog.sum():,.0f}")

print("="*60)