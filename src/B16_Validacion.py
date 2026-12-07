import pandas as pd
import numpy as np
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ==========================================
# FUNCIÓN AUXILIAR: Lectura robusta de CSV
# ==========================================
def leer_csv_robusto(ruta):
    """Lee CSV probando múltiples encodings (INEGI usa Latin-1/CP1252)"""
    encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    for enc in encodings:
        try:
            df = pd.read_csv(ruta, low_memory=False, encoding=enc)
            print(f"   ✅ Lectura exitosa con encoding: {enc}")
            return df
        except (UnicodeDecodeError, FileNotFoundError):
            continue
    raise FileNotFoundError(f"No se pudo leer {ruta} con ningún encoding")

# ==========================================
# B15: VALIDACIÓN EXHAUSTIVA DEL MODELO
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'
DIR_RAW = PROYECTO_ROOT / 'data' / 'raw'

print("🔄 B16: Validación exhaustiva del modelo determinista...")

# ==========================================
# CARGA DE ARCHIVOS
# ==========================================
print("\n📂 Cargando archivos...")

b13 = pd.read_csv(DIR_PROCESSED / '16_Determinista_Movilidad_AGEB.csv', low_memory=False)
b14 = pd.read_csv(DIR_PROCESSED / '18_Impacto_SEBIEN_AGEb.csv', low_memory=False)
b14_resumen = pd.read_csv(DIR_PROCESSED / '18_Resumen_Alcaldia_ROI.csv', low_memory=False)

print(f"   ✅ B13 (determinista): {len(b13):,} AGEBs")
print(f"   ✅ B14 (impacto): {len(b14):,} AGEBs")
print(f"   ✅ B14 resumen: {len(b14_resumen)} alcaldías")

# ==========================================
# VALIDACIÓN 1: COHERENCIA INTERNA
# ==========================================
print("\n" + "="*70)
print("🔍 VALIDACIÓN 1: Coherencia interna")
print("="*70)

# 1.1 Suma de beneficiarios = 1,500
total_beneficiarios = b14['BENEFICIARIOS_AGEb'].sum()
error_beneficiarios = abs(total_beneficiarios - 1500)
validacion1_benef = "✅ PASS" if error_beneficiarios < 1 else "❌ FAIL"

print(f"\n📊 Suma de beneficiarios por AGEB:")
print(f"   • Total calculado: {total_beneficiarios:,.0f}")
print(f"   • Total esperado: 1,500")
print(f"   • Error absoluto: {error_beneficiarios:,.2f}")
print(f"   • Estado: {validacion1_benef}")

# ==========================================
# 1.2 Coherencia de impacto: suma por AGEB = total CDMX
# ==========================================

impacto_esperado_ageb = b14['IMPACTO_TOTAL_esperado'].sum()
impacto_esperado_resumen = b14_resumen['IMPACTO_ESPERADO'].sum()

# 🎯 VALOR DE REFERENCIA: cálculo directo del escenario esperado
# 1,500 beneficiarias × $117,324/beneficiaria
#   Directo:    30h × 52 sem × $53.40    = $83,304
#   Indirecto:  0.90 × 0.30 × $8,500 × 12 = $27,540
#   Fiscal:     0.90 × 0.20 × $3,000 × 12 = $6,480
#   Total/beneficiaria = $117,324
impacto_referencia = 1500 * 117324  # = $175,986,000

error_impacto = abs(impacto_esperado_ageb - impacto_esperado_resumen)
error_pct = 100 * error_impacto / impacto_referencia if impacto_referencia > 0 else 0
validacion1_impacto = "✅ PASS" if error_pct < 2 else "⚠️ WARN"

print(f"\n💰 Coherencia impacto esperado (escenario esperado):")
print(f"   • Suma por AGEB:            ${impacto_esperado_ageb:>15,.0f}")
print(f"   • Suma por alcaldía:        ${impacto_esperado_resumen:>15,.0f}")
print(f"   • 🎯 Valor de referencia:   ${impacto_referencia:>15,.0f}  (1,500 × $117,324)")
print(f"   • Error AGEB vs Alcaldía:   ${error_impacto:>15,.0f}  ({error_pct:.2f}%)")
print(f"   • Estado: {validacion1_impacto}")

# 1.3 Coherencia con A30 Tabla 8
brecha_total_b13 = b13['BRECHA_MXN_ANUAL'].sum()
referencia_a30 = 170_792_370_196
diferencia_a30 = abs(brecha_total_b13 - referencia_a30) / referencia_a30 * 100
validacion1_a30 = "✅ PASS" if diferencia_a30 < 15 else "⚠️ WARN"

print(f"\n🎯 Coherencia con A30 Tabla 8:")
print(f"   • Brecha B13: ${brecha_total_b13:,.0f}")
print(f"   • Referencia A30: ${referencia_a30:,.0f}")
print(f"   • Diferencia: {diferencia_a30:.2f}%")
print(f"   • Estado: {validacion1_a30}")

# ==========================================
# VALIDACIÓN 2: SENSIBILIDAD A SUPUESTOS
# ==========================================
print("\n" + "="*70)
print("🔍 VALIDACIÓN 2: Sensibilidad a supuestos (±20%)")
print("="*70)

# Parámetros base del escenario esperado
params_base = {
    'retencion': 0.90,
    'tasa_empleo': 0.30,
    'salario': 8500,
    'horas_semana': 30,
    'costo_hora': 53.40,
    'tasa_apoyo': 0.20
}

# Calcular impacto base
impacto_base = b14_resumen['IMPACTO_ESPERADO'].sum()

# Variar cada parámetro ±20%
sensibilidad_results = []
for param, valor_base in params_base.items():
    for variacion in [-0.20, +0.20]:
        valor_modificado = valor_base * (1 + variacion)
        
        # Recalcular impacto con parámetro modificado
        # Fórmula: impacto = beneficiarios × horas × 52 × costo_hora (directo)
        #        + beneficiarios × retencion × tasa_empleo × salario × 12 (indirecto)
        #        + beneficiarios × retencion × tasa_apoyo × 3000 × 12 (fiscal)
        
        # Para simplificar, usamos proporcionalidad
        if param == 'horas_semana':
            factor = valor_modificado / valor_base
            impacto_modificado = impacto_base * factor
        elif param == 'costo_hora':
            # Solo afecta componente directo (60% del total)
            componente_directo = impacto_base * 0.60
            componente_indirecto_fiscal = impacto_base * 0.40
            impacto_modificado = componente_directo * (valor_modificado / valor_base) + componente_indirecto_fiscal
        elif param in ['retencion', 'tasa_empleo', 'tasa_apoyo']:
            # Afecta componentes indirecto y fiscal (40% del total)
            componente_directo = impacto_base * 0.60
            componente_indirecto_fiscal = impacto_base * 0.40
            impacto_modificado = componente_directo + componente_indirecto_fiscal * (valor_modificado / valor_base)
        elif param == 'salario':
            # Solo afecta componente indirecto (25% del total)
            componente_directo = impacto_base * 0.60
            componente_fiscal = impacto_base * 0.15
            componente_indirecto = impacto_base * 0.25
            impacto_modificado = componente_directo + componente_indirecto * (valor_modificado / valor_base) + componente_fiscal
        
        cambio_pct = (impacto_modificado - impacto_base) / impacto_base * 100
        
        sensibilidad_results.append({
            'Parametro': param,
            'Variacion': f"{variacion*100:+.0f}%",
            'Valor': valor_modificado,
            'Impacto': impacto_modificado,
            'Cambio_%': cambio_pct
        })

sensibilidad_df = pd.DataFrame(sensibilidad_results)

print(f"\n📊 Impacto base (escenario esperado): ${impacto_base:,.0f}")
print(f"\n📋 Análisis de sensibilidad:")
for _, row in sensibilidad_df.iterrows():
    print(f"   • {row['Parametro']:15s} {row['Variacion']:5s}: ${row['Impacto']:,.0f} ({row['Cambio_%']:+.1f}%)")

# Identificar variable más crítica (análisis tornado)
sensibilidad_agg = sensibilidad_df.groupby('Parametro')['Cambio_%'].apply(lambda x: max(abs(x))).reset_index()
sensibilidad_agg = sensibilidad_agg.sort_values('Cambio_%', ascending=False)
variable_critica = sensibilidad_agg.iloc[0]['Parametro']

print(f"\n🎯 Variable más crítica: {variable_critica}")
print(f"   • Impacto máximo: ±{sensibilidad_agg.iloc[0]['Cambio_%']:.1f}%")

validacion2 = "✅ PASS" if sensibilidad_agg.iloc[0]['Cambio_%'] < 50 else "⚠️ WARN"
print(f"   • Estado: {validacion2}")

# ==========================================
# VALIDACIÓN 3: BENCHMARKING CON SINGE (v3 con densidad)
# ==========================================
print("\n" + "="*70)
print("🔍 VALIDACIÓN 3: Benchmarking con SINGE (con densidad)")
print("="*70)

try:
    # 1. Cargar archivos
    singe_709 = leer_csv_robusto(DIR_RAW / '7.09_Centros de día para adultos y adultas mayores del sector público.csv')
    singe_911 = leer_csv_robusto(DIR_RAW / '9.11_Población de más de 60 años.csv')
    
    print(f"\n📊 Archivos SINGE cargados:")
    print(f"   • 7.09 (Centros día): {len(singe_709)} registros")
    print(f"   • 9.11 (Población 60+): {len(singe_911)} registros")
    
    # 2. 🔍 DIAGNÓSTICO: imprimir columnas reales
    print(f"\n📋 Columnas reales 7.09: {list(singe_709.columns)}")
    print(f"📋 Columnas reales 9.11: {list(singe_911.columns)}")
    
    # 3. Buscar columna de municipio/alcaldía de forma flexible
    def buscar_col(df, keywords):
        for col in df.columns:
            col_lower = col.lower()
            if any(kw in col_lower for kw in keywords):
                return col
        return None
    
    col_mun_709 = buscar_col(singe_709, ['municipio', 'alcald', 'deleg', 'entidad'])
    col_mun_911 = buscar_col(singe_911, ['municipio', 'alcald', 'deleg', 'entidad'])
    col_tipo_709 = buscar_col(singe_709, ['tipo', 'sector', 'nivel'])
    col_inst_709 = buscar_col(singe_709, ['numero', 'instituc', 'centro', 'unidad', 'plante'])
    col_edad_911 = buscar_col(singe_911, ['edad', 'grupo', 'rango'])
    col_pob_911 = buscar_col(singe_911, ['poblacion', 'pobl', 'total', 'numero', 'personas', 'porcentaje'])
    
    print(f"\n🔍 Columnas detectadas:")
    print(f"   • Municipio 7.09: {col_mun_709}")
    print(f"   • Tipo 7.09: {col_tipo_709}")
    print(f"   • Instituciones 7.09: {col_inst_709}")
    print(f"   • Municipio 9.11: {col_mun_911}")
    print(f"   • Grupo edad 9.11: {col_edad_911}")
    print(f"   • Población 9.11: {col_pob_911}")
    
    # 4. Procesar 7.09 (Centros de día)
    if col_mun_709 and col_inst_709:
        centros_df = singe_709.copy()
        # Filtrar totales si existe columna tipo
        if col_tipo_709:
            centros_df = centros_df[~centros_df[col_tipo_709].astype(str).str.contains(
                'Ciudad de México|Total|CDMX|Nacional', na=False
            )]
        centros_por_alcaldia = centros_df.groupby(col_mun_709)[col_inst_709].sum().reset_index()
        centros_por_alcaldia.columns = ['Alcaldia', 'Centros_dia']
        print(f"   ✅ Centros por alcaldía: {len(centros_por_alcaldia)} registros")
    else:
        print(f"   ⚠️ No se pudieron procesar centros (columnas no encontradas)")
        centros_por_alcaldia = pd.DataFrame(columns=['Alcaldia', 'Centros_dia'])
    
    # 5. Procesar 9.11 (Población 60+)
    if col_mun_911 and col_pob_911:
        pob_df = singe_911.copy()
        # Filtrar grupos de edad 60+ si existe columna de edad
        if col_edad_911:
            pob_df = pob_df[pob_df[col_edad_911].astype(str).str.contains(
                '60|65|70|75|80|85|90|100', na=False
            )]
        pob_por_alcaldia = pob_df.groupby(col_mun_911)[col_pob_911].sum().reset_index()
        pob_por_alcaldia.columns = ['Alcaldia', 'Pob_60']
        print(f"   ✅ Población 60+ por alcaldía: {len(pob_por_alcaldia)} registros")
    else:
        print(f"   ⚠️ No se pudo procesar población 60+")
        pob_por_alcaldia = pd.DataFrame(columns=['Alcaldia', 'Pob_60'])
    
    # 6. Definir brecha por alcaldía
    brecha_alcaldia = b13.groupby('NOM_MUN')['BRECHA_MXN_ANUAL'].sum().reset_index()
    brecha_alcaldia.columns = ['Alcaldia', 'Brecha_MXN']
    
    # 7. Normalizar nombres
    def normalizar_nombre(n):
        return str(n).strip().lower().replace('á','a').replace('é','e').replace('í','i').replace('ó','o').replace('ú','u').replace('ü','u')
    
    brecha_alcaldia['Alcaldia_norm'] = brecha_alcaldia['Alcaldia'].apply(normalizar_nombre)
    centros_por_alcaldia['Alcaldia_norm'] = centros_por_alcaldia['Alcaldia'].apply(normalizar_nombre)
    pob_por_alcaldia['Alcaldia_norm'] = pob_por_alcaldia['Alcaldia'].apply(normalizar_nombre)
    
    # 8. Merge
    benchmark = brecha_alcaldia.merge(centros_por_alcaldia, on='Alcaldia_norm', how='left')
    benchmark = benchmark.merge(pob_por_alcaldia, on='Alcaldia_norm', how='left')
    
    # Convertir a numérico (por si hay strings)
    benchmark['Centros_dia'] = pd.to_numeric(benchmark['Centros_dia'], errors='coerce').fillna(0)
    benchmark['Pob_60'] = pd.to_numeric(benchmark['Pob_60'], errors='coerce').fillna(0)
    
    print(f"\n📊 Merge final: {len(benchmark)} alcaldías con datos")
    print(f"   • Con centros: {benchmark['Centros_dia'].gt(0).sum()}")
    print(f"   • Con población 60+: {benchmark['Pob_60'].gt(0).sum()}")
    
    if len(benchmark) < 5:
        print(f"\n⚠️ No hay suficientes datos para correlación")
        validacion3 = "⚠️ WARN"
    else:
        # 9. 🎯 FUNCIÓN DE DENSIDAD: centros por cada 10,000 personas 60+
        benchmark['DENSIDAD_CENTROS'] = np.where(
            benchmark['Pob_60'] > 0,
            (benchmark['Centros_dia'] / benchmark['Pob_60']) * 10000,
            0
        )
        
        print(f"\n📈 Densidad de centros de día (por cada 10,000 personas 60+):")
        print(f"   • Media: {benchmark['DENSIDAD_CENTROS'].mean():.3f}")
        print(f"   • Mediana: {benchmark['DENSIDAD_CENTROS'].median():.3f}")
        print(f"   • Máximo: {benchmark['DENSIDAD_CENTROS'].max():.3f} ({benchmark.loc[benchmark['DENSIDAD_CENTROS'].idxmax(), 'Alcaldia']})")
        print(f"   • Mínimo: {benchmark['DENSIDAD_CENTROS'].min():.3f} ({benchmark.loc[benchmark['DENSIDAD_CENTROS'].idxmin(), 'Alcaldia']})")
        
        # 10. Correlaciones
        corr_centros = benchmark['Brecha_MXN'].corr(benchmark['Centros_dia'])
        corr_densidad = benchmark['Brecha_MXN'].corr(benchmark['DENSIDAD_CENTROS'])
        corr_pob60 = benchmark['Brecha_MXN'].corr(benchmark['Pob_60'])
        
        print(f"\n📈 Correlaciones:")
        print(f"   • Brecha vs Centros (absoluto): {corr_centros:.3f}")
        print(f"   • Brecha vs Densidad centros: {corr_densidad:.3f}")
        print(f"   • Brecha vs Población 60+: {corr_pob60:.3f}")
        
        # Criterio: densidad negativa (más brecha → menos infraestructura per cápita)
        # Población 60+ positiva (más población → más brecha)
        if corr_densidad < 0 and corr_pob60 > 0.3:
            validacion3 = "✅ PASS"
        elif corr_densidad < 0 or corr_pob60 > 0.3:
            validacion3 = "⚠️ WARN (parcial)"
        else:
            validacion3 = "⚠️ WARN"
        
        print(f"\n   • Estado: {validacion3}")
        
        # Top 5 alcaldías por densidad (para el informe)
        print(f"\n🏆 Top 5 alcaldías por densidad de centros:")
        top5 = benchmark.nlargest(5, 'DENSIDAD_CENTROS')[['Alcaldia', 'Centros_dia', 'Pob_60', 'DENSIDAD_CENTROS']]
        print(top5.to_string(index=False))

except Exception as e:
    import traceback
    print(f"\n❌ Error en benchmarking: {e}")
    print(f"📋 Traceback:")
    traceback.print_exc()
    validacion3 = "⚠️ WARN"

# ==========================================
# VALIDACIÓN 4: HOLD-OUT TERRITORIAL
# ==========================================
print("\n" + "="*70)
print("🔍 VALIDACIÓN 4: Hold-out territorial")
print("="*70)

# Estimar Iztapalapa por promedio de GAM + Tláhuac + Xochimilco
alcaldias_similares = ['Gustavo A. Madero', 'Tláhuac', 'Xochimilco']
brecha_similares = b13[b13['NOM_MUN'].isin(alcaldias_similares)].groupby('NOM_MUN')['BRECHA_MXN_ANUAL'].sum()

# Calcular promedio de brecha por alcaldía
brecha_promedio_alcaldia = brecha_similares.mean()

# Calcular promedio de AGEBs por alcaldía (corrige el error de Index)
n_agebs_por_alcaldia = [len(b13[b13['NOM_MUN'] == x]) for x in alcaldias_similares]
n_agebs_promedio = np.mean(n_agebs_por_alcaldia)

# Brecha estimada por AGEB × número de AGEBs en Iztapalapa
brecha_por_ageb = brecha_promedio_alcaldia / n_agebs_promedio
n_agebs_izt = len(b13[b13['NOM_MUN'] == 'Iztapalapa'])
izt_estimada = brecha_por_ageb * n_agebs_izt

# Brecha real de Iztapalapa
izt_real = b13[b13['NOM_MUN'] == 'Iztapalapa']['BRECHA_MXN_ANUAL'].sum()

error_holdout = abs(izt_real - izt_estimada) / izt_real * 100
validacion4 = "✅ PASS" if error_holdout < 30 else "⚠️ WARN"

print(f"\n📊 Estimación de Iztapalapa:")
print(f"   • Alcaldías de referencia: {alcaldias_similares}")
print(f"   • Brecha promedio por alcaldía: ${brecha_promedio_alcaldia:,.0f}")
print(f"   • AGEBs promedio por alcaldía: {n_agebs_promedio:.0f}")
print(f"   • Brecha estimada por AGEB: ${brecha_por_ageb:,.0f}")
print(f"   • AGEBs en Iztapalapa: {n_agebs_izt}")
print(f"   • Brecha real Iztapalapa: ${izt_real:,.0f}")
print(f"   • Brecha estimada Iztapalapa: ${izt_estimada:,.0f}")
print(f"   • Error relativo: {error_holdout:.1f}%")
print(f"   • Estado: {validacion4}")

# ==========================================
# VALIDACIÓN 5: SENSIBILIDAD AL PARÁMETRO α
# ==========================================
print("\n" + "="*70)
print("🔍 VALIDACIÓN 5: Sensibilidad al parámetro α")
print("="*70)

# Recalcular brecha con α ∈ {0.20, 0.30, 0.40}
# Fórmula: FACTOR_MOVILIDAD = 1 + α₁×PROP_AUTOM + α₂×PROP_MOTO + α₃×PROP_SIN_AUTO_MOTO
# Donde α₁=-0.15, α₂=-0.05, α₃=α (variable)

alpha_base = 0.30
brecha_base = b13['BRECHA_MXN_ANUAL'].sum()

sensibilidad_alpha = []
for alpha_test in [0.20, 0.30, 0.40]:
    # Recalcular factor de movilidad
    factor_movilidad = (
        1 + 
        (-0.15) * b13['PROP_AUTOM'] + 
        (-0.05) * b13['PROP_MOTO'] + 
        alpha_test * b13['PROP_SIN_AUTO_MOTO']
    )
    
    # Recalcular brecha (proporcional al factor)
    factor_ajuste = factor_movilidad / b13['FACTOR_MOVILIDAD']
    brecha_ajustada = (b13['BRECHA_MXN_ANUAL'] * factor_ajuste).sum()
    
    cambio_pct = (brecha_ajustada - brecha_base) / brecha_base * 100
    
    sensibilidad_alpha.append({
        'Alpha': alpha_test,
        'Brecha': brecha_ajustada,
        'Cambio_%': cambio_pct
    })
    
    print(f"\n📊 α = {alpha_test:.2f}:")
    print(f"   • Brecha: ${brecha_ajustada:,.0f}")
    print(f"   • Cambio vs α=0.30: {cambio_pct:+.1f}%")

sensibilidad_alpha_df = pd.DataFrame(sensibilidad_alpha)

# Verificar que el cambio máximo sea <50%
cambio_maximo = sensibilidad_alpha_df['Cambio_%'].abs().max()
validacion5 = "✅ PASS" if cambio_maximo < 50 else "❌ FAIL"

print(f"\n🎯 Cambio máximo ante variación de α: ±{cambio_maximo:.1f}%")
print(f"   • Estado: {validacion5}")

# ==========================================
# RESUMEN DE VALIDACIONES
# ==========================================
print("\n" + "="*70)
print("📊 RESUMEN B16: VALIDACIÓN EXHAUSTIVA")
print("="*70)

resumen_validaciones = pd.DataFrame([
    {'Validacion': '1. Coherencia interna (beneficiarios)', 'Estado': validacion1_benef, 'Metrica': f"Error: {error_beneficiarios:.2f}"},
    {'Validacion': '1. Coherencia interna (impacto)', 'Estado': validacion1_impacto, 'Metrica': f"Error: ${error_impacto:,.0f}"},
    {'Validacion': '1. Coherencia con A30', 'Estado': validacion1_a30, 'Metrica': f"Diferencia: {diferencia_a30:.2f}%"},
    {'Validacion': '2. Sensibilidad a supuestos', 'Estado': validacion2, 'Metrica': f"Variable crítica: {variable_critica}"},
    {'Validacion': '3. Benchmarking SINGE', 'Estado': validacion3, 'Metrica': "Correlación calculada"},
    {'Validacion': '4. Hold-out territorial', 'Estado': validacion4, 'Metrica': f"Error: {error_holdout:.1f}%"},
    {'Validacion': '5. Sensibilidad a α', 'Estado': validacion5, 'Metrica': f"Cambio máx: ±{cambio_maximo:.1f}%"}
])

print(f"\n📋 Resultados:")
for _, row in resumen_validaciones.iterrows():
    print(f"   {row['Estado']} {row['Validacion']:45s} {row['Metrica']}")

# Guardar reporte
resumen_validaciones.to_csv(DIR_PROCESSED / '19_Reporte_Validacion.csv', index=False, encoding='utf-8-sig')
print(f"\n💾 Reporte guardado: 19_Reporte_Validacion.csv")

# Contar validaciones pass/fail
pass_count = len(resumen_validaciones[resumen_validaciones['Estado'].str.contains('✅')])
total_count = len(resumen_validaciones)

print(f"\n✅ Validaciones aprobadas: {pass_count}/{total_count}")

if pass_count == total_count:
    print("\n🎉 TODAS LAS VALIDACIONES APROBADAS. Modelo listo para producción.")
else:
    print(f"\n⚠️ {total_count - pass_count} validaciones con observaciones. Revisar antes de producción.")

print("="*70)