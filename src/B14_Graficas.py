import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ==========================================
# B14: GRÁFICAS TERRITORIALES DE LA BRECHA
# Insumo: B13 Determinista con Movilidad v2
# ==========================================
PROYECTO_ROOT = Path(__file__).resolve().parent.parent
DIR_PROCESSED = PROYECTO_ROOT / 'data' / 'processed'
DIR_GRAFICAS = PROYECTO_ROOT / 'docs' / 'Graficas'
DIR_GRAFICAS.mkdir(parents=True, exist_ok=True)

# Paleta institucional (azul + naranja + grises)
PALETA = {
    'primario': '#1B4F72',     # Azul oscuro
    'secundario': '#E67E22',   # Naranja
    'terciario': '#2ECC71',    # Verde
    'cuaternario': '#8E44AD',  # Morado
    'gris_claro': '#D5DBDB',
    'gris_oscuro': '#2C3E50',
    'fondo': '#F8F9FA'
}

# Top 8 alcaldías por brecha (para colorear scatter)
TOP_ALCALDIAS = [
    'Iztapalapa', 'Gustavo A. Madero', 'Álvaro Obregón', 'Tlalpan',
    'Coyoacán', 'Cuajimalpa de Morelos', 'Venustiano Carranza', 'Miguel Hidalgo'
]

print("🔄 B14: Generando gráficas territoriales...")

# ==========================================
# 1. CARGAR DATOS
# ==========================================
archivo_b13 = DIR_PROCESSED / '16_Determinista_Movilidad_AGEB.csv'
if not archivo_b13.exists():
    # Fallback: buscar cualquier archivo B13 determinista
    archivos_alt = list(DIR_PROCESSED.glob('B13_Determinista*.csv'))
    if archivos_alt:
        archivo_b13 = archivos_alt[0]
    else:
        raise FileNotFoundError(f"No se encontró archivo B13 en {DIR_PROCESSED}")

df = pd.read_csv(archivo_b13, low_memory=False)
print(f"   ✅ Datos cargados: {len(df):,} AGEBs")

# Filtrar AGEBs con brecha > 0 (excluir no habitacionales)
df_pos = df[df['BRECHA_MXN_ANUAL'] > 0].copy()
print(f"   ✅ AGEBs con brecha > 0: {len(df_pos):,}")

# ==========================================
# CONFIGURACIÓN GLOBAL DE GRÁFICAS
# ==========================================
sns.set_theme(style='whitegrid', font='DejaVu Sans')
plt.rcParams.update({
    'figure.facecolor': PALETA['fondo'],
    'axes.facecolor': 'white',
    'axes.edgecolor': PALETA['gris_oscuro'],
    'axes.labelcolor': PALETA['gris_oscuro'],
    'text.color': PALETA['gris_oscuro'],
    'xtick.color': PALETA['gris_oscuro'],
    'ytick.color': PALETA['gris_oscuro'],
    'font.size': 11,
    'axes.titlesize': 14,
    'axes.titleweight': 'bold'
})

# ==========================================
# GRÁFICA 1: HISTOGRAMA DE BRECHA MONETARIA
# ==========================================
print("\n📊 Gráfica 1: Histograma de brecha monetaria...")

fig1, ax1 = plt.subplots(figsize=(12, 6))

# Bins en millones de pesos
bins = [0, 10, 50, 100, 200, 300, 500, 1000]
labels = ['<10M', '10-50M', '50-100M', '100-200M', '200-300M', '300-500M', '>500M']
df_pos['RANGO_BRECHA'] = pd.cut(
    df_pos['BRECHA_MXN_ANUAL'] / 1e6, bins=bins, labels=labels, right=False
)

conteo = df_pos['RANGO_BRECHA'].value_counts().sort_index()

barras = ax1.bar(
    range(len(conteo)), conteo.values,
    color=[PALETA['primario']] * (len(conteo)-1) + [PALETA['secundario']],
    edgecolor='white', linewidth=0.5
)

ax1.set_xticks(range(len(conteo)))
ax1.set_xticklabels(labels, rotation=45, ha='right')
ax1.set_ylabel('Número de AGEBs', fontweight='bold')
ax1.set_title(
    'Distribución de la brecha monetaria por AGEB (CDMX 2025)\n'
    'Ajuste por movilidad (α=0.30)',
    color=PALETA['primario']
)

# Anotar valores sobre barras
for barra, valor in zip(barras, conteo.values):
    ax1.text(
        barra.get_x() + barra.get_width()/2,
        barra.get_height() + 10,
        f'{valor}',
        ha='center', va='bottom', fontweight='bold', color=PALETA['gris_oscuro']
    )

# Línea de mediana (cálculo directo del índice del bin)
mediana_millones = df_pos['BRECHA_MXN_ANUAL'].median() / 1e6
bin_edges = [0, 10, 50, 100, 200, 300, 500, 1000]
mediana_idx = 0
for i in range(len(bin_edges) - 1):
    if bin_edges[i] <= mediana_millones < bin_edges[i+1]:
        mediana_idx = i
        break

ax1.axvline(
    x=mediana_idx,
    color=PALETA['secundario'], 
    linestyle='--', 
    linewidth=2, 
    alpha=0.7,
    label=f'Mediana: ${mediana_millones:,.1f}M'
)
ax1.legend(loc='upper right', fontsize=9)

ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
plt.tight_layout()
plt.savefig(DIR_GRAFICAS / '17_01_Histograma_Brecha_Monetaria.png', dpi=300, bbox_inches='tight')
plt.close()
print(f"   ✅ Guardada: 01_Histograma_Brecha_Monetaria.png")

# ==========================================
# GRÁFICA 2: MAPA DE CALOR POR ALCALDÍA
# ==========================================
print("\n📊 Gráfica 2: Mapa de calor por alcaldía...")

# Agrupar por alcaldía
alcaldias = df_pos.groupby('NOM_MUN').agg({
    'BRECHA_MXN_ANUAL': 'sum',
    'POB_POTENCIAL': 'sum',
    'AGEB': 'count'
}).rename(columns={'AGEB': 'N_AGEBS'})

alcaldias['BRECHA_MXN_MILLONES'] = alcaldias['BRECHA_MXN_ANUAL'] / 1e6
alcaldias = alcaldias.sort_values('BRECHA_MXN_ANUAL', ascending=True)

fig2, ax2 = plt.subplots(figsize=(10, 10))

# Heatmap: brecha (eje X) vs población potencial (eje Y)
# Usamos scatter con tamaño de burbuja = número de AGEBs
scatter = ax2.scatter(
    alcaldias['BRECHA_MXN_MILLONES'],
    alcaldias['POB_POTENCIAL'] / 1000,
    s=alcaldias['N_AGEBS'] * 30,
    c=range(len(alcaldias)),
    cmap='YlOrRd',
    alpha=0.7,
    edgecolors='white',
    linewidth=1
)

# Anotar alcaldías
for idx, row in alcaldias.iterrows():
    ax2.annotate(
        idx,
        (row['BRECHA_MXN_MILLONES'], row['POB_POTENCIAL'] / 1000),
        fontsize=9, fontweight='bold',
        xytext=(5, 5), textcoords='offset points'
    )

ax2.set_xlabel('Brecha monetaria acumulada (millones MXN)', fontweight='bold')
ax2.set_ylabel('Población potencial NPEA_F (miles)', fontweight='bold')
ax2.set_title(
    'Mapa de calor: Brecha × Población potencial por alcaldía\n'
    'Tamaño de burbuja = número de AGEBs',
    color=PALETA['primario']
)

ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)
plt.tight_layout()
plt.savefig(DIR_GRAFICAS / '17_02_Heatmap_Alcaldia_Brecha_Potencial.png', dpi=300, bbox_inches='tight')
plt.close()
print(f"   ✅ Guardada: 02_Heatmap_Alcaldia_Brecha_Potencial.png")

# ==========================================
# GRÁFICA 3: BOXPLOT DE FACTOR_MOVILIDAD POR ALCALDÍA
# ==========================================
print("\n📊 Gráfica 3: Boxplot de factor de movilidad...")

# Top 10 alcaldías por número de AGEBs
top10_alc = df_pos['NOM_MUN'].value_counts().head(10).index.tolist()
df_box = df_pos[df_pos['NOM_MUN'].isin(top10_alc)].copy()

fig3, ax3 = plt.subplots(figsize=(12, 6))

boxplot = sns.boxplot(
    data=df_box,
    x='NOM_MUN',
    y='FACTOR_MOVILIDAD',
    ax=ax3,
    palette=[PALETA['primario']] * len(top10_alc),
    width=0.6,
    fliersize=3,
    linewidth=1.5
)

# Línea de referencia en 1.0 (sin ajuste)
ax3.axhline(y=1.0, color=PALETA['secundario'], linestyle='--', linewidth=2, label='Factor = 1.0 (sin ajuste)')

ax3.set_xticklabels(ax3.get_xticklabels(), rotation=45, ha='right', fontsize=10)
ax3.set_ylabel('Factor de movilidad', fontweight='bold')
ax3.set_xlabel('Alcaldía', fontweight='bold')
ax3.set_title(
    'Distribución del factor de movilidad por alcaldía\n'
    'Valores > 1.0: mayor intensidad de cuidado (vulnerabilidad)',
    color=PALETA['primario']
)
ax3.legend(loc='upper right')
ax3.spines['top'].set_visible(False)
ax3.spines['right'].set_visible(False)
plt.tight_layout()
plt.savefig(DIR_GRAFICAS / '17_03_Boxplot_Factor_Movilidad_Alcaldia.png', dpi=300, bbox_inches='tight')
plt.close()
print(f"   ✅ Guardada: 03_Boxplot_Factor_Movilidad_Alcaldia.png")

# ==========================================
# GRÁFICA 4: SCATTER BRECHA vs POB_POTENCIAL (coloreado por alcaldía)
# ==========================================
print("\n📊 Gráfica 4: Scatter brecha vs población potencial...")

fig4, ax4 = plt.subplots(figsize=(12, 8))

# Colorear: top alcaldías vs "otras"
df_scatter = df_pos.copy()
df_scatter['ALCALDIA_TOP'] = df_scatter['NOM_MUN'].apply(
    lambda x: x if x in TOP_ALCALDIAS else 'Otras'
)

# Paleta para scatter
paleta_scatter = {
    'Iztapalapa': PALETA['primario'],
    'Gustavo A. Madero': PALETA['secundario'],
    'Álvaro Obregón': PALETA['terciario'],
    'Tlalpan': PALETA['cuaternario'],
    'Coyoacán': '#1ABC9C',
    'Cuajimalpa de Morelos': '#E74C3C',
    'Venustiano Carranza': '#F39C12',
    'Miguel Hidalgo': '#9B59B6',
    'Otras': PALETA['gris_claro']
}

for alcaldia, color in paleta_scatter.items():
    subset = df_scatter[df_scatter['ALCALDIA_TOP'] == alcaldia]
    if len(subset) > 0:
        ax4.scatter(
            subset['POB_POTENCIAL'],
            subset['BRECHA_MXN_ANUAL'] / 1e6,
            alpha=0.5, s=20,
            color=color,
            label=alcaldia,
            edgecolors='white', linewidth=0.3
        )

ax4.set_xlabel('Población potencial NPEA_F', fontweight='bold')
ax4.set_ylabel('Brecha monetaria (millones MXN)', fontweight='bold')
ax4.set_title(
    'Relación brecha monetaria × población potencial por AGEB\n'
    'Coloreado por alcaldía (top 8 + otras)',
    color=PALETA['primario']
)
ax4.legend(loc='upper left', fontsize=9, framealpha=0.9)
ax4.spines['top'].set_visible(False)
ax4.spines['right'].set_visible(False)
plt.tight_layout()
plt.savefig(DIR_GRAFICAS / '17_04_Scatter_Brecha_vs_Potencial_Alcaldia.png', dpi=300, bbox_inches='tight')
plt.close()
print(f"   ✅ Guardada: 04_Scatter_Brecha_vs_Potencial_Alcaldia.png")

# ==========================================
# GRÁFICA 5: TOP 20 AGEBs POR BRECHA MONETARIA
# ==========================================
print("\n📊 Gráfica 5: Top 20 AGEBs por brecha monetaria...")

top20 = df_pos.nlargest(20, 'BRECHA_MXN_ANUAL')[
    ['NOM_MUN', 'AGEB', 'BRECHA_MXN_ANUAL', 'POB_POTENCIAL', 'FACTOR_MOVILIDAD']
].copy()

# Etiqueta combinada: Alcaldía - AGEB
top20['ETIQUETA'] = top20['NOM_MUN'] + ' - ' + top20['AGEB']

fig5, ax5 = plt.subplots(figsize=(10, 10))

barras_h = ax5.barh(
    range(len(top20)),
    top20['BRECHA_MXN_ANUAL'] / 1e6,
    color=[PALETA['primario'] if i < 10 else PALETA['secundario'] for i in range(len(top20))],
    edgecolor='white',
    height=0.7
)

ax5.set_yticks(range(len(top20)))
ax5.set_yticklabels(top20['ETIQUETA'], fontsize=9)
ax5.invert_yaxis()

ax5.set_xlabel('Brecha monetaria (millones MXN)', fontweight='bold')
ax5.set_title(
    'Top 20 AGEBs con mayor brecha monetaria de cuidados\n'
    'CDMX 2025 (ajuste por movilidad α=0.30)',
    color=PALETA['primario']
)

# Anotar valores
for i, (barra, valor) in enumerate(zip(barras_h, top20['BRECHA_MXN_ANUAL'] / 1e6)):
    ax5.text(
        barra.get_width() + 2,
        barra.get_y() + barra.get_height()/2,
        f'${valor:,.0f}M',
        va='center', fontsize=9, fontweight='bold',
        color=PALETA['gris_oscuro']
    )

ax5.spines['top'].set_visible(False)
ax5.spines['right'].set_visible(False)
plt.tight_layout()
plt.savefig(DIR_GRAFICAS / '17_05_Top20_AGEbs_Brecha_Monetaria.png', dpi=300, bbox_inches='tight')
plt.close()
print(f"   ✅ Guardada: 05_Top20_AGEbs_Brecha_Monetaria.png")

# ==========================================
# RESUMEN EJECUTIVO
# ==========================================
print("\n" + "="*70)
print("📊 RESUMEN B14: GRÁFICAS TERRITORIALES")
print("="*70)
print(f"📍 AGEBs analizadas: {len(df):,}")
print(f"📍 AGEBs con brecha > 0: {len(df_pos):,}")
print(f"💰 Brecha total CDMX: ${df_pos['BRECHA_MXN_ANUAL'].sum():,.0f}")
print(f"🎓 Población potencial total: {df_pos['POB_POTENCIAL'].sum():,.0f}")
print(f"📁 Gráficas guardadas en: {DIR_GRAFICAS}")
print(f"\n📋 Archivos generados:")
for f in sorted(DIR_GRAFICAS.glob('*.png')):
    print(f"   • {f.name}")
print("="*70)

print("\n✅ B14 Gráficas completado. Listo para informe final.")