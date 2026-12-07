import pandas as pd
import numpy as np
from pathlib import Path

# ==========================================
# B15: IMPACTO SEBIEN + ROI SOCIAL
# Distribución a nivel AGEB, agregación a nivel alcaldía
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'

print("🔄 B15: Impacto SEBIEN + ROI Social (3 escenarios)...")

# ==========================================
# BLOQUE 1: CARGAR B13 v2
# ==========================================
print("\n📂 BLOQUE 1: Cargando B13 v2...")
b13 = pd.read_csv(DIR_PROCESSED / '16_Determinista_Movilidad_v2_AGEb.csv', low_memory=False)
print(f"   ✅ AGEBs cargadas: {len(b13):,}")

# ==========================================
# BLOQUE 2: CALCULAR SCORE HÍBRIDO
# ==========================================
print("\n🎯 BLOQUE 2: Calculando score híbrido...")
# Score = BRECHA × POB_POTENCIAL × (1 - PROP_AUTOM)
b13['SCORE_HIBRIDO'] = (
    b13['BRECHA_MXN_ANUAL'] * 
    b13['POB_POTENCIAL'] * 
    (1 - b13['PROP_AUTOM'])
)

# Excluir AGEBs con score = 0 (sin población receptora)
b13_validas = b13[b13['SCORE_HIBRIDO'] > 0].copy()
print(f"   ✅ AGEBs con score > 0: {len(b13_validas):,}")

# ==========================================
# BLOQUE 3: DISTRIBUIR 1,500 BENEFICIARIOS POR AGEB
# ==========================================
print("\n👥 BLOQUE 3: Distribuyendo 1,500 beneficiarios...")
TOTAL_BENEFICIARIOS = 1500

# Distribución proporcional al score
b13_validas['BENEFICIARIOS_AGEb'] = (
    TOTAL_BENEFICIARIOS * (b13_validas['SCORE_HIBRIDO'] / b13_validas['SCORE_HIBRIDO'].sum())
).round().astype(int)

# Ajustar para que suma = 1,500 exactos
diferencia = TOTAL_BENEFICIARIOS - b13_validas['BENEFICIARIOS_AGEb'].sum()
if diferencia != 0:
    # Agregar/quitar de la AGEB con mayor score
    idx_max = b13_validas['SCORE_HIBRIDO'].idxmax()
    b13_validas.loc[idx_max, 'BENEFICIARIOS_AGEb'] += diferencia

print(f"   ✅ Total beneficiarios distribuidos: {b13_validas['BENEFICIARIOS_AGEb'].sum()}")

# ==========================================
# BLOQUE 4: TRES ESCENARIOS
# ==========================================
print("\n📊 BLOQUE 4: Definiendo tres escenarios...")

escenarios = {
    'pesimista': {
        'retencion': 0.80,
        'tasa_empleo': 0.20,
        'salario': 6500,
        'horas_semana': 25,
        'costo_hora': 45.00,
        'tasa_apoyo': 0.10,
        'probabilidad': 0.20
    },
    'esperado': {
        'retencion': 0.90,
        'tasa_empleo': 0.30,
        'salario': 8500,
        'horas_semana': 30,
        'costo_hora': 53.40,
        'tasa_apoyo': 0.20,
        'probabilidad': 0.60
    },
    'optimista': {
        'retencion': 1.00,
        'tasa_empleo': 0.40,
        'salario': 10000,
        'horas_semana': 35,
        'costo_hora': 60.00,
        'tasa_apoyo': 0.30,
        'probabilidad': 0.20
    }
}

# ==========================================
# BLOQUE 5: CALCULAR IMPACTO POR AGEB (3 ESCENARIOS)
# ==========================================
print("\n💰 BLOQUE 5: Calculando impacto por AGEB y escenario...")

INVERSION_TOTAL = 7_350_000
COSTO_POR_BENEFICIARIO = INVERSION_TOTAL / TOTAL_BENEFICIARIOS  # $4,900

for nombre_esc, params in escenarios.items():
    print(f"   📈 Escenario {nombre_esc}...")
    
    # Impacto directo: beneficiarios × horas × 52 sem × costo_hora
    b13_validas[f'IMPACTO_DIRECTO_{nombre_esc}'] = (
        b13_validas['BENEFICIARIOS_AGEb'] * 
        params['horas_semana'] * 52 * params['costo_hora']
    )
    
    # Impacto indirecto: beneficiarios × retención × tasa_empleo × salario × 12
    b13_validas[f'IMPACTO_INDIRECTO_{nombre_esc}'] = (
        b13_validas['BENEFICIARIOS_AGEb'] * 
        params['retencion'] * params['tasa_empleo'] * params['salario'] * 12
    )
    
    # Impacto fiscal: beneficiarios × retención × tasa_apoyo × $3,000 × 12
    b13_validas[f'IMPACTO_FISCAL_{nombre_esc}'] = (
        b13_validas['BENEFICIARIOS_AGEb'] * 
        params['retencion'] * params['tasa_apoyo'] * 3000 * 12
    )
    
    # Impacto total
    b13_validas[f'IMPACTO_TOTAL_{nombre_esc}'] = (
        b13_validas[f'IMPACTO_DIRECTO_{nombre_esc}'] +
        b13_validas[f'IMPACTO_INDIRECTO_{nombre_esc}'] +
        b13_validas[f'IMPACTO_FISCAL_{nombre_esc}']
    )
    
    # Inversión por AGEB
    b13_validas[f'INVERSION_AGEb'] = b13_validas['BENEFICIARIOS_AGEb'] * COSTO_POR_BENEFICIARIO
    
    # ROI por AGEB
    b13_validas[f'ROI_{nombre_esc}'] = (
        (b13_validas[f'IMPACTO_TOTAL_{nombre_esc}'] - b13_validas['INVERSION_AGEb']) / 
        b13_validas['INVERSION_AGEb'].replace(0, np.nan)
    )

# ==========================================
# BLOQUE 6: AGREGAR POR ALCALDÍA
# ==========================================
print("\n🗺️  BLOQUE 6: Agregando por alcaldía...")

alcaldias = b13_validas.groupby('NOM_MUN').agg({
    'BENEFICIARIOS_AGEb': 'sum',
    'INVERSION_AGEb': 'sum',
    'SCORE_HIBRIDO': 'sum'
}).reset_index()

# Calcular impacto por alcaldía para cada escenario
for nombre_esc in escenarios.keys():
    impacto_alc = b13_validas.groupby('NOM_MUN')[f'IMPACTO_TOTAL_{nombre_esc}'].sum().reset_index()
    impacto_alc.columns = ['NOM_MUN', f'IMPACTO_TOTAL_{nombre_esc}']
    alcaldias = alcaldias.merge(impacto_alc, on='NOM_MUN', how='left')
    
    # ROI por alcaldía
    alcaldias[f'ROI_{nombre_esc}'] = (
        (alcaldias[f'IMPACTO_TOTAL_{nombre_esc}'] - alcaldias['INVERSION_AGEb']) / 
        alcaldias['INVERSION_AGEb'].replace(0, np.nan)
    )

# Ordenar por beneficiarios (descendente)
alcaldias = alcaldias.sort_values('BENEFICIARIOS_AGEb', ascending=False)

print(f"   ✅ Alcaldías procesadas: {len(alcaldias)}")

# ==========================================
# BLOQUE 7: PROYECCIÓN A 4 AÑOS (VALOR ESPERADO)
# ==========================================
print("\n📈 BLOQUE 7: Proyección a 4 años...")

# Calcular valor esperado ponderado
alcaldias['IMPACTO_ESPERADO'] = sum(
    alcaldias[f'IMPACTO_TOTAL_{esc}'] * escenarios[esc]['probabilidad']
    for esc in escenarios.keys()
)

alcaldias['ROI_ESPERADO'] = (
    (alcaldias['IMPACTO_ESPERADO'] - alcaldias['INVERSION_AGEb']) / 
    alcaldias['INVERSION_AGEb'].replace(0, np.nan)
)

# Proyección a 4 años
alcaldias['IMPACTO_4_ANOS'] = alcaldias['IMPACTO_ESPERADO'] * 4
alcaldias['BENEFICIO_NETO_4_ANOS'] = alcaldias['IMPACTO_4_ANOS'] - alcaldias['INVERSION_AGEb']

# ==========================================
# BLOQUE 8: GUARDAR RESULTADOS
# ==========================================
print("\n💾 BLOQUE 8: Guardando resultados...")

# CSV a nivel AGEB
cols_ageb = ['ENTIDAD', 'NOM_MUN', 'AGEB', 'SCORE_HIBRIDO', 'BENEFICIARIOS_AGEb', 'INVERSION_AGEb']
for esc in escenarios.keys():
    cols_ageb.extend([
        f'IMPACTO_DIRECTO_{esc}', f'IMPACTO_INDIRECTO_{esc}', 
        f'IMPACTO_FISCAL_{esc}', f'IMPACTO_TOTAL_{esc}', f'ROI_{esc}'
    ])

b13_validas[cols_ageb].to_csv(
    DIR_PROCESSED / '18_Impacto_SEBIEN_AGEb.csv',
    index=False, encoding='utf-8-sig'
)
print(f"   ✅ AGEBs: B15_Impacto_SEBIEN_AGEb.csv ({len(b13_validas):,} filas)")

# CSV a nivel alcaldía
cols_alc = ['NOM_MUN', 'BENEFICIARIOS_AGEb', 'INVERSION_AGEb', 'SCORE_HIBRIDO']
for esc in escenarios.keys():
    cols_alc.extend([f'IMPACTO_TOTAL_{esc}', f'ROI_{esc}'])
cols_alc.extend(['IMPACTO_ESPERADO', 'ROI_ESPERADO', 'IMPACTO_4_ANOS', 'BENEFICIO_NETO_4_ANOS'])

alcaldias[cols_alc].to_csv(
    DIR_PROCESSED / '18_Resumen_Alcaldia_ROI.csv',
    index=False, encoding='utf-8-sig'
)
print(f"   ✅ Alcaldías: B15_Resumen_Alcaldia_ROI.csv ({len(alcaldias)} filas)")

# ==========================================
# BLOQUE 9: RESUMEN EJECUTIVO
# ==========================================
print("\n" + "="*70)
print("📊 RESUMEN B15: IMPACTO SEBIEN + ROI SOCIAL")
print("="*70)

print(f"\n📍 Total beneficiarios: {TOTAL_BENEFICIARIOS:,} NPEA_F")
print(f"💰 Inversión total: ${INVERSION_TOTAL:,.0f}")
print(f"💵 Costo por beneficiaria: ${COSTO_POR_BENEFICIARIO:,.0f}")

print(f"\n📈 Tres escenarios:")
for nombre_esc, params in escenarios.items():
    impacto_total = b13_validas[f'IMPACTO_TOTAL_{nombre_esc}'].sum()
    roi = impacto_total / INVERSION_TOTAL
    print(f"   • {nombre_esc.capitalize()}: ${impacto_total:,.0f} (ROI: {roi:.1f}x)")

# Valor esperado
impacto_esperado = alcaldias['IMPACTO_ESPERADO'].sum()
roi_esperado = impacto_esperado / INVERSION_TOTAL
print(f"\n🎯 Valor esperado (ponderado): ${impacto_esperado:,.0f}")
print(f"📈 ROI esperado: {roi_esperado:.1f}x")

# Proyección a 4 años
beneficio_4_anos = alcaldias['BENEFICIO_NETO_4_ANOS'].sum()
print(f"\n📅 Proyección a 4 años:")
print(f"   • Beneficio neto acumulado: ${beneficio_4_anos:,.0f}")
print(f"   • ROI a 4 años: {beneficio_4_anos / INVERSION_TOTAL:.1f}x")

# Top 5 alcaldías
print(f"\n🏆 Top 5 alcaldías por beneficiarios:")
top5 = alcaldias.head(5)[['NOM_MUN', 'BENEFICIARIOS_AGEb', 'INVERSION_AGEb', 'IMPACTO_ESPERADO', 'ROI_ESPERADO']]
print(top5.to_string(index=False))

print("\n" + "="*70)
print("✅ B15 completado. Listo para B16 (Validación).")
print("="*70)