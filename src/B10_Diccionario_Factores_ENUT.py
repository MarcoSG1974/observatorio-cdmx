import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# DICCIONARIO MAESTRO DE FACTORES DE EXPANSIÓN
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 Construyendo diccionario maestro de factores...")

# ------------------------------------------
# 1. CARGAR ARCHIVOS CON LLAVES Y FACTORES
# ------------------------------------------
archivos_factores = {
    'ENUT_CaractCuid': {
        'path': DIR_PROCESSED / '7_Caract_Cuid_Parentesco_ENUT_Proc.csv',
        'llaves': ['LLAVEVIV', 'LLAVEHOG'],
        'factor': 'FAC_HOG'
    },
    'ENUT_CaractEcon': {
        'path': DIR_PROCESSED / '10_Caract_Econ_Hogar_ENUT_Proc.csv',
        'llaves': ['LLAVEVIV', 'LLAVEHOG'],
        'factor': 'FAC_HOG_NUM'
    },
    'ENUT_Vivienda': {
        'path': DIR_PROCESSED / '12_Vivienda_ENUT_Proc.csv',
        'llaves': ['LLAVEVIV'],
        'factor': 'FAC_VIV_NUM'
    },
    'ENASIC_Demanda': {
        'path': DIR_PROCESSED / '8_Demanda_Receptores_Cuidado_ENASIC_Proc.csv',
        'llaves': ['LLAVEVIV', 'LLAVEHOG'],
        'factor': 'FAC_HOG'
    },
    'ENASIC_Oferta': {
        'path': DIR_PROCESSED / '9_Oferta_Cuid_ENASIC_Proc.csv',
        'llaves': ['LLAVEVIV', 'LLAVEHOG', 'LLAVEMOD'],
        'factor': 'FAC_CUI'
    }
}

factores_por_fuente = {}
for nombre, config in archivos_factores.items():
    if not config['path'].exists():
        print(f"   ⚠️  {nombre}: archivo no encontrado")
        continue
    
    df = pd.read_csv(config['path'], usecols=config['llaves'] + [config['factor']], 
                     low_memory=False)
    
    # Convertir factor a numérico
    df[config['factor']] = pd.to_numeric(df[config['factor']], errors='coerce')
    
    # Agrupar por llaves de hogar (para FAC_CUI que es a nivel persona)
    if 'LLAVEHOG' in config['llaves']:
        llave_hogar = config['llaves'][:2]  # LLAVEVIV + LLAVEHOG
        # Para ENASIC (FAC_CUI), sumamos los factores de todas las personas del hogar
        if config['factor'] == 'FAC_CUI':
            df_hogar = df.groupby(llave_hogar)[config['factor']].sum().reset_index()
            df_hogar.rename(columns={config['factor']: f'{nombre}_FAC_CUI_SUM'}, inplace=True)
        else:
            # Para ENUT, tomamos el factor del hogar (debería ser único por hogar)
            df_hogar = df.groupby(llave_hogar)[config['factor']].first().reset_index()
            df_hogar.rename(columns={config['factor']: f'{nombre}_FACTOR'}, inplace=True)
        
        factores_por_fuente[nombre] = df_hogar
        print(f"   ✅ {nombre}: {len(df_hogar):,} hogares únicos")
    else:
        # Solo vivienda (sin LLAVEHOG)
        df.rename(columns={config['factor']: f'{nombre}_FACTOR_VIV'}, inplace=True)
        factores_por_fuente[nombre] = df
        print(f"   ✅ {nombre}: {len(df):,} viviendas")

# ------------------------------------------
# 2. CONSTRUIR DICCIONARIO MAESTRO A NIVEL HOGAR
# ------------------------------------------
print("\n🔗 Uniendo factores a nivel hogar...")

# Empezar con el factor maestro (FAC_HOG_NUM de CaractEcon)
if 'ENUT_CaractEcon' in factores_por_fuente:
    diccionario = factores_por_fuente['ENUT_CaractEcon'][['LLAVEVIV', 'LLAVEHOG', 'ENUT_CaractEcon_FACTOR']].copy()
    diccionario.rename(columns={'ENUT_CaractEcon_FACTOR': 'FACTOR_MAESTRO'}, inplace=True)
else:
    print("   ❌ No se encontró FAC_HOG_NUM; usando FAC_HOG de CaractCuid")
    diccionario = factores_por_fuente['ENUT_CaractCuid'][['LLAVEVIV', 'LLAVEHOG', 'ENUT_CaractCuid_FACTOR']].copy()
    diccionario.rename(columns={'ENUT_CaractCuid_FACTOR': 'FACTOR_MAESTRO'}, inplace=True)

# Unir los demás factores
for nombre, df in factores_por_fuente.items():
    if nombre == 'ENUT_CaractEcon':
        continue  # Ya lo usamos como maestro
    
    if 'LLAVEHOG' in df.columns:
        col_factor = [c for c in df.columns if c.endswith('_FACTOR') or c.endswith('_FAC_CUI_SUM')][0]
        diccionario = diccionario.merge(
            df[['LLAVEVIV', 'LLAVEHOG', col_factor]], 
            on=['LLAVEVIV', 'LLAVEHOG'], 
            how='left'
        )
    elif nombre == 'ENUT_Vivienda':
        # Vivienda solo tiene LLAVEVIV
        col_factor = [c for c in df.columns if c.endswith('_FACTOR_VIV')][0]
        diccionario = diccionario.merge(
            df[['LLAVEVIV', col_factor]], 
            on=['LLAVEVIV'], 
            how='left'
        )

# ------------------------------------------
# 3. VALIDACIÓN CRUZADA
# ------------------------------------------
print("\n🔍 Validación cruzada de factores...")

# Comparar FACTOR_MAESTRO vs FAC_VIV_NUM (deberían ser muy similares)
if 'ENUT_Vivienda_FACTOR_VIV' in diccionario.columns:
    diff_viv = (diccionario['FACTOR_MAESTRO'] - diccionario['ENUT_Vivienda_FACTOR_VIV']).abs()
    print(f"   📊 Diferencia media entre FAC_HOG_NUM y FAC_VIV_NUM: {diff_viv.mean():.2f}")
    print(f"   📊 Diferencia máxima: {diff_viv.max():.2f}")
    
    # Si la diferencia es > 10%, alertar
    if diff_viv.mean() > diccionario['FACTOR_MAESTRO'].mean() * 0.1:
        print("   ⚠️  ALERTA: Diferencia significativa entre factores de hogar y vivienda")

# ------------------------------------------
# 4. GUARDAR DICCIONARIO
# ------------------------------------------
ARCHIVO_DICCIONARIO = DIR_PROCESSED / '13_Diccionario_Factores_ENUT.csv'
diccionario.to_csv(ARCHIVO_DICCIONARIO, index=False, encoding='utf-8-sig')
print(f"\n✅ Diccionario maestro guardado: {ARCHIVO_DICCIONARIO}")
print(f"📊 Total de hogares con factor: {len(diccionario):,}")
print(f"📊 Factor promedio: {diccionario['FACTOR_MAESTRO'].mean():.2f}")
print(f"📊 Factor mediano: {diccionario['FACTOR_MAESTRO'].median():.2f}")

# ------------------------------------------
# 5. RESUMEN EJECUTIVO
# ------------------------------------------
print("\n" + "="*60)
print("📋 RESUMEN DEL DICCIONARIO MAESTRO")
print("="*60)
print(f"🔑 Llave primaria: LLAVEVIV + LLAVEHOG")
print(f"📏 Factor maestro: FAC_HOG_NUM (ENUT CaractEcon)")
print(f"🏠 Factores adicionales: {len([c for c in diccionario.columns if 'FACTOR' in c or 'FAC' in c]) - 1}")
print(f"📊 Rango de factor maestro: {diccionario['FACTOR_MAESTRO'].min():.0f} - {diccionario['FACTOR_MAESTRO'].max():.0f}")
print("="*60)