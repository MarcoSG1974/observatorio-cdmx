import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.simplefilter(action='ignore', category=pd.errors.PerformanceWarning)

# ==========================================
# 1. CONFIGURACIÓN (PATRÓN DORADO)
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
ARCHIVO_ENTRADA = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tsdem.csv'
ARCHIVO_TVAR = PROYECTO_ROOT / 'data' / 'raw' / 'enut_tvar_crea.csv'
ARCHIVO_SALIDA = PROYECTO_ROOT / 'data' / 'processed' / '7_Caract_Cuid_Parentesco_ENUT_Proc.csv'

APLICAR_EXPANSION = True

print("🔄 Iniciando extracción ENUT 2024: Características del Cuidador (Patrón Dorado)...")
print(f"📂 Entrada: {ARCHIVO_ENTRADA}")

if not ARCHIVO_ENTRADA.exists():
    raise FileNotFoundError(f"❌ No se encuentra: {ARCHIVO_ENTRADA}")

# ==========================================
# 2. CARGA DE TABLAS
# ==========================================
print("\n📂 Cargando tabla sociodemográfica (enut_tsdem.csv)...")

cols_tsdem = [
    'LLAVEVIV', 'LLAVEHOG', 'LLAVESDE', 'CVE_ENT',
    'PAREN', 'SEXO', 'EDAD',
    'P3_6_1', 'P3_6_2', 'P3_6_3', 'P3_6_4',
    'P3_6_5', 'P3_6_6', 'P3_6_7', 'P3_6_8',
    'FAC_HOG'
]

df_tsdem = pd.read_csv(ARCHIVO_ENTRADA, low_memory=False, dtype=str, usecols=cols_tsdem)
print(f"✅ Registros tsdem cargados: {len(df_tsdem):,}")

# Cargar tvar_crea para FAC_PER
if ARCHIVO_TVAR.exists():
    print(f"\n📂 Cargando tabla de variables creadas (enut_tvar_crea.csv)...")
    df_tvar = pd.read_csv(ARCHIVO_TVAR, low_memory=False, 
                          usecols=['LLAVEMOD', 'FAC_PER'], 
                          dtype={'LLAVEMOD': str, 'FAC_PER': str})
    print(f"✅ Registros tvar_crea cargados: {len(df_tvar):,}")
else:
    df_tvar = None
    print("⚠️  tvar_crea no encontrado, FAC_PER no disponible")

# ==========================================
# 3. DICCIONARIO DE CÓDIGOS ESPECIALES (ENUT)
# ==========================================
DICCIONARIO_CODIGOS_ENUT_A11 = {
    # EDAD: 00-96 válidos, 97 (97+), 98 (No sabe 12+), 99 (No sabe <12)
    'EDAD': {'top_code': 97, 'na_codes': ['98', '99', 'b', ''], 'min_valido': 0, 'max_valido': 96},
    
    # Discapacidad (P3_6_1 a P3_6_8): 1-4 válidos, 9 (No sabe), b (Blanco)
    'P3_6_1': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_2': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_3': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_4': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_5': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_6': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_7': {'top_code': None, 'na_codes': ['9', 'b', '']},
    'P3_6_8': {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # PAREN: 1-8 válidos, 9 (No especificado), b (Blanco)
    'PAREN': {'top_code': None, 'na_codes': ['9', 'b', '']},
    
    # SEXO: 1, 2 válidos
    'SEXO': {'top_code': None, 'na_codes': ['b', '']},
}

# ==========================================
# 4. FUNCIÓN MAESTRA DE PROCESAMIENTO CON FLAGS
# ==========================================
def procesar_con_flag(df, col, top_code=None, na_codes=None, min_valido=None, max_valido=None):
    """
    Convierte columna a numérico generando:
    - {col}_NUM: valor numérico limpio (NaN para NA, top-code preservado)
    - {col}_TOP: bandera 1 si es top-code, 0 en otro caso
    - {col}_NA:  bandera 1 si es código NA, 0 en otro caso
    """
    if na_codes is None:
        na_codes = ['b', '']
    
    # Convertir a numérico
    val = pd.to_numeric(df[col], errors='coerce')
    
    # Crear banderas
    flag_top = f"{col}_TOP"
    flag_na = f"{col}_NA"
    
    # Bandera de top-code
    if top_code is not None:
        df[flag_top] = (val >= top_code).astype(int)
    else:
        df[flag_top] = 0
    
    # Bandera de NA
    df[flag_na] = val.isna().astype(int)
    for codigo in na_codes:
        es_na = df[col].astype(str) == str(codigo)
        df.loc[es_na, flag_na] = 1
        val = val.where(~es_na, np.nan)
        df.loc[es_na, flag_top] = 0
    
    # Validar rango
    if min_valido is not None and max_valido is not None:
        fuera_rango = (val < min_valido) | (val > max_valido)
        fuera_rango = fuera_rango & (val < top_code) if top_code else fuera_rango
        df.loc[fuera_rango & ~df[flag_top].astype(bool), flag_na] = 1
        val = val.where(~fuera_rango, np.nan)
    
    # Asignar columna numérica
    df[f"{col}_NUM"] = val
    
    return df

# ==========================================
# 5. FILTRO CDMX
# ==========================================
print("\n🏙️ Filtrando CDMX (CVE_ENT = '09')...")
df = df_tsdem[df_tsdem['CVE_ENT'] == '09'].copy()
print(f"✅ Registros CDMX: {len(df):,}")

# ==========================================
# 6. APLICAR PROCESAMIENTO CON FLAGS
# ==========================================
print("\n🔧 Procesando variables con flags...")

for col, config in DICCIONARIO_CODIGOS_ENUT_A11.items():
    if col in df.columns:
        df = procesar_con_flag(df, col, **config)

# JOIN con tvar_crea para FAC_PER
if df_tvar is not None:
    df = df.merge(df_tvar, left_on='LLAVESDE', right_on='LLAVEMOD', how='left')
    if 'LLAVEMOD' in df.columns:
        df = df.drop(columns=['LLAVEMOD'])
    print("✅ JOIN con tvar_crea completado")

# Convertir FAC_PER y FAC_HOG a numérico
df['FAC_PER_NUM'] = pd.to_numeric(df['FAC_PER'], errors='coerce')
df['FAC_HOG_NUM'] = pd.to_numeric(df['FAC_HOG'], errors='coerce').fillna(0)

# Calcular miembros por hogar
miembros_hogar = df.groupby(['LLAVEVIV', 'LLAVEHOG']).size().reset_index(name='MIEMBROS_HOGAR')
df = df.merge(miembros_hogar, on=['LLAVEVIV', 'LLAVEHOG'], how='left')

# Imputación de FAC_PER para menores de 12
df['FAC_PER_FINAL'] = np.where(
    (df['EDAD_NUM'] < 12) & (df['FAC_PER_NUM'].isna() | (df['FAC_PER_NUM'] == 0)),
    df['FAC_HOG_NUM'] / df['MIEMBROS_HOGAR'],
    df['FAC_PER_NUM']
)

# Fallback: mediana nacional
mediana_fac = df['FAC_PER_FINAL'].median()
df['FAC_PER_FINAL'] = df['FAC_PER_FINAL'].fillna(mediana_fac)
df['FAC_PER_NUM'] = df['FAC_PER_FINAL']

print(f"✅ Imputación completada. FAC_PER mediana: {mediana_fac:.2f}")

# ==========================================
# 7. BANDERAS DE DISCAPACIDAD (CORREGIDAS)
# ==========================================
print("\n🔧 Construyendo banderas de discapacidad...")

# Discapacidad: P3_6_* == 3 (mucha dificultad) o 4 (no puede hacerlo)
# Excluir NA (9, b)
cols_disc_map = {
    'PCDISC_VIS': 'P3_6_1', 'PCDISC_AUD': 'P3_6_2', 'PCLIM_BRA': 'P3_6_3',
    'PCDISC_MOT': 'P3_6_4', 'PCDISC_MEN': 'P3_6_5', 'PCDISC_MOT2': 'P3_6_6',
    'PCDISC_LENG': 'P3_6_7', 'PCLIM_PMEN': 'P3_6_8'
}

for col_name, col_orig in cols_disc_map.items():
    col_num = f"{col_orig}_NUM"
    # Solo considerar valores válidos (1-4), excluir NA
    df[col_name] = np.where(df[col_num].isin([3, 4]), 1, 0)

# Discapacidad total
df['PCON_DISC'] = df[list(cols_disc_map.keys())].sum(axis=1)
df['PCON_DISC'] = np.where(df['PCON_DISC'] > 0, 1, 0)
df['PSIND_LIM'] = np.where(df['PCON_DISC'] == 0, 1, 0)

print("✅ Banderas de discapacidad construidas")

# ==========================================
# 7.5 CALCULAR FACTOR DE HOGAR (NUEVO)
# ==========================================
print("\n🔧 Calculando factor de hogar...")

# Opción A: Si FAC_HOG_NUM ya existe en el DataFrame (viene de tsdem)
if 'FAC_HOG_NUM' in df.columns:
    # Usar el factor de hogar directamente
    df['FAC_HOG_FINAL'] = df['FAC_HOG_NUM']
    print(f"   ✅ Usando FAC_HOG_NUM existente")
else:
    # Opción B: Calcular FAC_HOG como suma de FAC_PER por hogar
    df['FAC_HOG_FINAL'] = df.groupby(['LLAVEVIV', 'LLAVEHOG'])['FAC_PER_FINAL'].transform('sum')
    print(f"   ✅ Calculando FAC_HOG como suma de FAC_PER por hogar")

print(f"   📊 FAC_HOG_FINAL promedio: {df['FAC_HOG_FINAL'].mean():.2f}")
print(f"   📊 FAC_HOG_FINAL mediana: {df['FAC_HOG_FINAL'].median():.2f}")

# ==========================================
# 8. AGREGACIÓN POR HOGAR (SIN SESGOS)
# ==========================================
print("\n🏠 Agregando características por hogar...")

resultados = []

for llave_viv, grupo_hogar in df.groupby('LLAVEVIV'):
    for llave_hog, hogar in grupo_hogar.groupby('LLAVEHOG'):
        
        fila = {
            'LLAVEVIV': llave_viv,
            'LLAVEHOG': llave_hog,
            'FAC_HOG': hogar['FAC_HOG_FINAL'].iloc[0],
        }
        
        # POBHOG: conteo real de personas
        fila['POBHOG'] = len(hogar)
        
        # Identificar jefatura
        jefes = hogar[hogar['PAREN_NUM'] == 1]
        if len(jefes) > 0:
            sexo_jefe = jefes.iloc[0]['SEXO_NUM']
            fila['PHOGJEF_F'] = 1 if sexo_jefe == 2 else 0
            fila['PHOGJEF_M'] = 1 if sexo_jefe == 1 else 0
        else:
            fila['PHOGJEF_F'] = 0
            fila['PHOGJEF_M'] = 0
        
        # Procesar cada rol
        roles = [
            ('JEFE_F', 1, 2),           # Jefe(a) mujer
            ('JEFE_M', 1, 1),           # Jefe(a) hombre
            ('ESPOSA', 2, None),        # Esposa(o)/compañera(o)
            ('HIJA_O', 3, None),        # Hija(o)
            ('NIETA_O', 4, None),       # Nieta(o)
            ('NUERA_YERNO', 5, None),   # Nuera o yerno
            ('MADRE_PADRE_SUEGRA', 6, None),  # Madre, padre o suegra (juntos)
            ('OTRO_PARENTESCO', 7, None),     # Otro parentesco
            ('SIN_PARENTESCO', 8, None),      # Sin parentesco
        ]
        
        for rol_nombre, paren, sexo in roles:
            miembros_rol = hogar[hogar['PAREN_NUM'] == paren]
            if sexo is not None:
                miembros_rol = miembros_rol[miembros_rol['SEXO_NUM'] == sexo]
            
            count_rol = len(miembros_rol)
            
            # Bandera de existencia
            fila[f'PAR_{rol_nombre}'] = 1 if count_rol > 0 else 0
            
            if count_rol > 0:
                # EDAD: PROMEDIO excluyendo top-coded (97) y NA
                edades_validas = miembros_rol[miembros_rol['EDAD_NUM'].notna() & (miembros_rol['EDAD_TOP'] == 0)]['EDAD_NUM']
                if len(edades_validas) > 0:
                    fila[f'PAR_{rol_nombre}_EDAD'] = edades_validas.mean()
                else:
                    fila[f'PAR_{rol_nombre}_EDAD'] = np.nan
                
                # Banderas de calidad para edad
                fila[f'PAR_{rol_nombre}_EDAD_NA'] = miembros_rol['EDAD_NA'].sum()
                fila[f'PAR_{rol_nombre}_EDAD_TOP'] = miembros_rol['EDAD_TOP'].sum()
                
                # Discapacidad: SUMA (cuántas personas tienen discapacidad)
                fila[f'PAR_{rol_nombre}_DISC'] = miembros_rol['PCON_DISC'].sum()
                fila[f'PAR_{rol_nombre}_SINDLIM'] = miembros_rol['PSIND_LIM'].sum()
                
                # Tipos de discapacidad: SUMA
                for disc_col in ['PCDISC_VIS', 'PCDISC_AUD', 'PCLIM_BRA', 'PCDISC_MOT', 
                                 'PCDISC_MEN', 'PCDISC_MOT2', 'PCDISC_LENG', 'PCLIM_PMEN']:
                    fila[f'PAR_{rol_nombre}_{disc_col}'] = miembros_rol[disc_col].sum()
            else:
                fila[f'PAR_{rol_nombre}_EDAD'] = np.nan
                fila[f'PAR_{rol_nombre}_EDAD_NA'] = 0
                fila[f'PAR_{rol_nombre}_EDAD_TOP'] = 0
                fila[f'PAR_{rol_nombre}_DISC'] = 0
                fila[f'PAR_{rol_nombre}_SINDLIM'] = 0
                for disc_col in ['PCDISC_VIS', 'PCDISC_AUD', 'PCLIM_BRA', 'PCDISC_MOT', 
                                 'PCDISC_MEN', 'PCDISC_MOT2', 'PCDISC_LENG', 'PCLIM_PMEN']:
                    fila[f'PAR_{rol_nombre}_{disc_col}'] = 0
        
        resultados.append(fila)

df_final = pd.DataFrame(resultados)

# ==========================================
# 9. BLOQUE UNIVERSAL DE EXPANSIÓN (CORREGIDO)
# ==========================================
if APLICAR_EXPANSION:
    print("\n⚙️ [MODO PRODUCCIÓN] Aplicando factor de expansión...")
    
    # CORRECCIÓN: Forzar FAC_HOG porque df_final es a nivel HOGAR
    # (ya no usar detección automática sobre df, que es a nivel persona)
    factor_col = 'FAC_HOG'
    
    if factor_col not in df_final.columns:
        raise ValueError(f"❌ Error: '{factor_col}' no existe en df_final. "
                         f"Verifica que la agregación por hogar incluya el factor.")
    
    # Asegurar tipo numérico
    df_final[factor_col] = pd.to_numeric(df_final[factor_col], errors='coerce').fillna(1)
    
    # Identificar columnas a expandir (excluir llaves y el propio factor)
    llaves_y_factores = ['LLAVEVIV', 'LLAVEHOG', factor_col]
    cols_a_expandir = [col for col in df_final.columns if col not in llaves_y_factores]
    
    # Aplicar expansión
    for col in cols_a_expandir:
        df_final[col] = pd.to_numeric(df_final[col], errors='coerce').fillna(0) * df_final[factor_col]
    
    print(f"   ✅ Expansión aplicada usando '{factor_col}' (nivel HOGAR)")
    print(f"   📊 Total estimado (Hogares CDMX): {df_final[factor_col].sum():,.0f}")
    print(f"   📊 Total estimado (Personas CDMX): {df_final['POBHOG'].sum():,.0f}")
else:
    print("\n⚠️ [MODO VALIDACIÓN] Datos sin ponderar.")

# ==========================================
# 10. GUARDADO
# ==========================================
print("\n💾 Guardando archivo...")

ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
df_final.to_csv(ARCHIVO_SALIDA, index=False, encoding='utf-8-sig')

print(f"\n✅ Script completado!")
print(f"📊 Total de hogares procesados: {len(df_final):,}")
print(f"📊 Columnas generadas: {len(df_final.columns)}")
print(f"📂 Archivo guardado: {ARCHIVO_SALIDA}")

# ==========================================
# 11. VALIDACIÓN Y REPORTE
# ==========================================
print("\n" + "="*60)
print("📊 RESUMEN DE VALIDACIÓN")
print("="*60)

print(f"\n🔍 Distribución de jefatura:")
print(f"   - Jefatura femenina: {df_final['PHOGJEF_F'].sum():,} hogares ({df_final['PHOGJEF_F'].mean()*100:.1f}%)")
print(f"   - Jefatura masculina: {df_final['PHOGJEF_M'].sum():,} hogares ({df_final['PHOGJEF_M'].mean()*100:.1f}%)")

print(f"\n🔍 Calidad de datos (Edad NA/TOP por rol):")
for rol in ['JEFE_F', 'JEFE_M', 'HIJA_O', 'MADRE_PADRE']:
    col_na = f'PAR_{rol}_EDAD_NA'
    col_top = f'PAR_{rol}_EDAD_TOP'
    if col_na in df_final.columns:
        na_count = df_final[col_na].sum()
        top_count = df_final[col_top].sum()
        print(f"   - {rol}: {na_count} NA, {top_count} top-coded (97+)")

print(f"\n🔍 Discapacidad por rol:")
for rol in ['JEFE_F', 'JEFE_M', 'HIJA_O', 'MADRE_PADRE']:
    col_disc = f'PAR_{rol}_DISC'
    if col_disc in df_final.columns:
        disc_count = df_final[col_disc].sum()
        print(f"   - {rol}: {disc_count} personas con discapacidad")

print(f"\n📊 POBHOG total: {df_final['POBHOG'].sum():,}")
print("="*60)