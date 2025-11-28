import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# Configuration de la page
st.set_page_config(
    page_title="Dashboard Veille Réglementaire CEE",
    page_icon="📋",
    layout="wide"
)

# CSS personnalisé
st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 20px;
        border-radius: 15px;
        color: white;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0,0,0,0.1);
    }
    .metric-card-success {
        background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%);
    }
    .metric-card-warning {
        background: linear-gradient(135deg, #F2994A 0%, #F2C94C 100%);
    }
    .metric-card-danger {
        background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%);
    }
    .metric-value {
        font-size: 2.5rem;
        font-weight: bold;
        margin: 10px 0;
    }
    .metric-label {
        font-size: 0.9rem;
        opacity: 0.9;
    }
    .stMetric {
        background-color: #f8f9fa;
        padding: 15px;
        border-radius: 10px;
        border-left: 4px solid #667eea;
    }
    h1 {
        color: #2c3e50;
        border-bottom: 3px solid #667eea;
        padding-bottom: 10px;
    }
    h2, h3 {
        color: #34495e;
    }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_data(uploaded_file):
    """Charge et prépare les données"""
    # Charger spécifiquement la feuille "VR FICHE CEE"
    try:
        df = pd.read_excel(uploaded_file, sheet_name="VR FICHE CEE")
    except ValueError:
        # Si la feuille n'existe pas, afficher les feuilles disponibles
        xl = pd.ExcelFile(uploaded_file)
        st.error(f"❌ Feuille 'VR FICHE CEE' non trouvée. Feuilles disponibles : {xl.sheet_names}")
        return None

    # Colonnes de dates à convertir
    date_cols = [
        'Date de publication', 'Date de la prise en vigueur',
        'Date de prise en charge par le pole contrôle',
        'Date de prise en charge par le gestionnaire',
        'Fiche CEE révisée à compter de quelle date',
        "Date de la révision de l'AH  (et cadre de contribution si nécessaire) par le gestionnaire",
        'Fiche CEE abrogée à compter de quelle date',
        'Fiche CEE Crée à compter de quelle date',
        "Date de la création de l'AH  (et cadre de contribution si nécessaire) par le gestionnaire"
    ]

    for col in date_cols:
        if col in df.columns:
            # Convertir en datetime avec format mixte pour éviter les warnings
            df[col] = pd.to_datetime(df[col], errors='coerce', dayfirst=True, format='mixed')

    # Calculs des indicateurs
    today = pd.Timestamp.now().normalize()

    # Entrée en vigueur
    df['ENTRE_EN_VIGUEUR'] = df['Date de la prise en vigueur'].apply(
        lambda x: 'OUI' if pd.notna(x) and x < today else 'NON'
    )

    # Délai d'application (marge de travail)
    df['Delai_Application'] = (df['Date de la prise en vigueur'] - df['Date de publication']).dt.days

    # Délai de traitement (AH - Entrée en vigueur)
    date_ah = df["Date de la révision de l'AH  (et cadre de contribution si nécessaire) par le gestionnaire"]
    df['Delai_Traitement'] = (date_ah - df['Date de la prise en vigueur']).dt.days

    # Respect indicateur
    df['RESPECT_INDICATEUR'] = df['Delai_Traitement'].apply(
        lambda x: 'OUI' if pd.notna(x) and x <= 0 else ('NON' if pd.notna(x) else 'N/A')
    )

    # Formation
    if 'FORMATION DES EQUIPES' in df.columns:
        df['Formation_Status'] = df['FORMATION DES EQUIPES'].fillna('NON')
    else:
        df['Formation_Status'] = 'NON'

    # Urgence depuis Commentaire
    if 'COMMENTAIRE' in df.columns:
        df['Urgence'] = df['COMMENTAIRE'].fillna('NON RENSEIGNE')
    else:
        df['Urgence'] = 'NON RENSEIGNE'

    # Versions GK
    if 'VERSION ACTUELLE SUR GK' in df.columns and 'DERNIERE VERSION' in df.columns:
        df['Version_OK'] = df.apply(
            lambda row: 'OUI' if row['VERSION ACTUELLE SUR GK'] == row['DERNIERE VERSION']
            else (
                'N/A' if pd.isna(row['DERNIERE VERSION']) or row['DERNIERE VERSION'] in ['NON DEVELOPPE', 'PAS IMPACT']
                else 'NON'), axis=1
        )
    else:
        df['Version_OK'] = 'N/A'

    return df


def create_gauge(value, title, color_ranges=None):
    """Crée une jauge circulaire"""
    if color_ranges is None:
        color_ranges = [(0, 50, "red"), (50, 75, "orange"), (75, 100, "green")]

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        title={'text': title, 'font': {'size': 16}},
        number={'suffix': '%', 'font': {'size': 28}},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 1},
            'bar': {'color': "#667eea"},
            'steps': [
                {'range': [r[0], r[1]], 'color': r[2]} for r in color_ranges
            ],
            'threshold': {
                'line': {'color': "black", 'width': 4},
                'thickness': 0.75,
                'value': value
            }
        }
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=50, b=20))
    return fig


def main():
    st.title("📋 Dashboard Veille Réglementaire CEE")
    st.markdown("**Suivi de la conformité réglementaire - GREEN ZONE**")

    # Upload du fichier
    uploaded_file = st.sidebar.file_uploader(
        "📁 Charger le fichier Excel",
        type=['xlsx', 'xls'],
        help="Charger le fichier Indicateur.xlsx"
    )

    if uploaded_file is None:
        st.info("👆 Veuillez charger votre fichier Excel via la barre latérale pour commencer l'analyse.")
        st.markdown("""
        ### 📌 Ce dashboard permet de suivre :
        - ✅ **Taux de conformité** : % des AH réalisés avant l'entrée en vigueur
        - 📚 **Formations** : % des formations réalisées
        - 🔄 **Versions GREENKEE** : Suivi des mises à jour
        - ⏱️ **Délais** : Analyse des marges de travail et performance
        """)
        return

    # Chargement des données
    df = load_data(uploaded_file)

    # Vérifier si les données ont été chargées correctement
    if df is None:
        return

    # === FILTRES ===
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔍 Filtres")

    # Filtre par type
    types_disponibles = df['Type'].dropna().unique().tolist()
    types_selectionnes = st.sidebar.multiselect(
        "Type de texte",
        types_disponibles,
        default=types_disponibles
    )

    # Filtre par urgence
    urgences_disponibles = df['Urgence'].dropna().unique().tolist()
    urgences_selectionnees = st.sidebar.multiselect(
        "Niveau d'urgence",
        urgences_disponibles,
        default=urgences_disponibles
    )

    # Filtre entrée en vigueur
    entree_vigueur = st.sidebar.radio(
        "Entrée en vigueur",
        ["Tous", "OUI", "NON"]
    )

    # Application des filtres
    df_filtered = df[
        (df['Type'].isin(types_selectionnes)) &
        (df['Urgence'].isin(urgences_selectionnees))
        ]

    if entree_vigueur != "Tous":
        df_filtered = df_filtered[df_filtered['ENTRE_EN_VIGUEUR'] == entree_vigueur]

    # === KPIs PRINCIPAUX ===
    st.markdown("## 📊 Indicateurs Clés")

    col1, col2, col3, col4 = st.columns(4)

    # KPI 1: Respect Indicateur
    respect_df = df_filtered[df_filtered['RESPECT_INDICATEUR'].isin(['OUI', 'NON'])]
    if len(respect_df) > 0:
        taux_respect = (respect_df['RESPECT_INDICATEUR'] == 'OUI').sum() / len(respect_df) * 100
    else:
        taux_respect = 0

    with col1:
        color = "🟢" if taux_respect >= 75 else ("🟡" if taux_respect >= 50 else "🔴")
        st.metric(
            label=f"{color} Respect Indicateur",
            value=f"{taux_respect:.1f}%",
            delta=f"{(respect_df['RESPECT_INDICATEUR'] == 'OUI').sum()}/{len(respect_df)} textes"
        )

    # KPI 2: Formations
    formation_df = df_filtered[df_filtered['Formation_Status'].isin(['OUI', 'NON'])]
    if len(formation_df) > 0:
        taux_formation = (formation_df['Formation_Status'] == 'OUI').sum() / len(formation_df) * 100
    else:
        taux_formation = 0

    with col2:
        color = "🟢" if taux_formation >= 75 else ("🟡" if taux_formation >= 50 else "🔴")
        st.metric(
            label=f"{color} Formations Réalisées",
            value=f"{taux_formation:.1f}%",
            delta=f"{(formation_df['Formation_Status'] == 'OUI').sum()}/{len(formation_df)} textes"
        )

    # KPI 3: Versions à jour
    version_df = df_filtered[df_filtered['Version_OK'].isin(['OUI', 'NON'])]
    if len(version_df) > 0:
        taux_version = (version_df['Version_OK'] == 'OUI').sum() / len(version_df) * 100
    else:
        taux_version = 0

    with col3:
        color = "🟢" if taux_version >= 75 else ("🟡" if taux_version >= 50 else "🔴")
        st.metric(
            label=f"{color} Versions GK à jour",
            value=f"{taux_version:.1f}%",
            delta=f"{(version_df['Version_OK'] == 'OUI').sum()}/{len(version_df)} fiches"
        )

    # KPI 4: Textes entrés en vigueur
    with col4:
        entres_vigueur = (df_filtered['ENTRE_EN_VIGUEUR'] == 'OUI').sum()
        total = len(df_filtered)
        st.metric(
            label="📅 Textes entrés en vigueur",
            value=f"{entres_vigueur}/{total}",
            delta=f"{entres_vigueur / total * 100:.1f}%" if total > 0 else "0%"
        )

    # === JAUGES ===
    st.markdown("---")
    col1, col2, col3 = st.columns(3)

    with col1:
        fig = create_gauge(
            taux_respect,
            "Taux de Conformité",
            [(0, 50, "#ffcccb"), (50, 75, "#ffe4b5"), (75, 100, "#90EE90")]
        )
        st.plotly_chart(fig, width='stretch')

    with col2:
        fig = create_gauge(
            taux_formation,
            "Taux de Formation",
            [(0, 50, "#ffcccb"), (50, 75, "#ffe4b5"), (75, 100, "#90EE90")]
        )
        st.plotly_chart(fig, width='stretch')

    with col3:
        fig = create_gauge(
            taux_version,
            "Versions à jour",
            [(0, 50, "#ffcccb"), (50, 75, "#ffe4b5"), (75, 100, "#90EE90")]
        )
        st.plotly_chart(fig, width='stretch')

    # === ANALYSE DES DÉLAIS ===
    st.markdown("---")
    st.markdown("## ⏱️ Analyse des Délais")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### Délai d'Application (Marge de travail)")
        delai_app = df_filtered['Delai_Application'].dropna()
        if len(delai_app) > 0:
            fig = px.histogram(
                delai_app,
                nbins=20,
                labels={'value': 'Jours', 'count': 'Nombre de textes'},
                color_discrete_sequence=['#667eea']
            )
            fig.update_layout(
                showlegend=False,
                xaxis_title="Jours entre publication et entrée en vigueur",
                yaxis_title="Nombre de textes"
            )
            st.plotly_chart(fig, width='stretch')
            st.info(f"📊 Moyenne: **{delai_app.mean():.0f} jours** | Médiane: **{delai_app.median():.0f} jours**")
        else:
            st.warning("Pas de données disponibles")

    with col2:
        st.markdown("### Délai de Traitement (Performance)")
        delai_trait = df_filtered['Delai_Traitement'].dropna()
        if len(delai_trait) > 0:
            colors = ['#38ef7d' if x <= 0 else '#e74c3c' for x in delai_trait]
            fig = px.histogram(
                delai_trait,
                nbins=20,
                labels={'value': 'Jours', 'count': 'Nombre de textes'},
                color_discrete_sequence=['#764ba2']
            )
            fig.add_vline(x=0, line_dash="dash", line_color="red", annotation_text="Date limite")
            fig.update_layout(
                showlegend=False,
                xaxis_title="Jours (négatif = en avance, positif = en retard)",
                yaxis_title="Nombre de textes"
            )
            st.plotly_chart(fig, width='stretch')
            st.info(
                f"📊 Moyenne: **{delai_trait.mean():.0f} jours** | En avance: **{(delai_trait <= 0).sum()}** | En retard: **{(delai_trait > 0).sum()}**")
        else:
            st.warning("Pas de données disponibles")

    # === RÉPARTITIONS ===
    st.markdown("---")
    st.markdown("## 📈 Répartitions")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### Par Type de Texte")
        type_counts = df_filtered['Type'].value_counts()
        fig = px.pie(
            values=type_counts.values,
            names=type_counts.index,
            color_discrete_sequence=px.colors.qualitative.Set2
        )
        fig.update_traces(textposition='inside', textinfo='percent+label')
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width='stretch')

    with col2:
        st.markdown("### Par Niveau d'Urgence")
        urgence_counts = df_filtered['Urgence'].value_counts()
        colors_map = {'URGENT': '#e74c3c', 'NON URGENT': '#3498db', 'PAS IMPACT': '#95a5a6'}
        fig = px.pie(
            values=urgence_counts.values,
            names=urgence_counts.index,
            color=urgence_counts.index,
            color_discrete_map=colors_map
        )
        fig.update_traces(textposition='inside', textinfo='percent+label')
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width='stretch')

    with col3:
        st.markdown("### Conformité par Type")
        if len(respect_df) > 0:
            conf_by_type = respect_df.groupby('Type')['RESPECT_INDICATEUR'].apply(
                lambda x: (x == 'OUI').sum() / len(x) * 100
            ).reset_index()
            conf_by_type.columns = ['Type', 'Taux']
            fig = px.bar(
                conf_by_type,
                x='Type',
                y='Taux',
                color='Taux',
                color_continuous_scale=['#e74c3c', '#f39c12', '#27ae60']
            )
            fig.update_layout(yaxis_title="Taux de conformité (%)")
            st.plotly_chart(fig, width='stretch')
        else:
            st.warning("Pas de données disponibles")

    # === TABLEAUX DÉTAILLÉS ===
    st.markdown("---")
    st.markdown("## 📋 Détails")

    tab1, tab2, tab3, tab4 = st.tabs([
        "⚠️ Textes en Retard",
        "📚 Formations Manquantes",
        "🔄 Versions Non à Jour",
        "📄 Tous les Textes"
    ])

    with tab1:
        retards = df_filtered[df_filtered['RESPECT_INDICATEUR'] == 'NON'][
            ['Type', 'NOR', 'Arrêté', 'Date de la prise en vigueur', 'Delai_Traitement', 'Urgence']
        ].copy()
        retards.columns = ['Type', 'NOR', 'Arrêté', 'Entrée en vigueur', 'Retard (jours)', 'Urgence']
        if len(retards) > 0:
            st.dataframe(retards.sort_values('Retard (jours)', ascending=False), width='stretch')
            st.error(f"⚠️ **{len(retards)} texte(s) en retard**")
        else:
            st.success("✅ Aucun texte en retard !")

    with tab2:
        sans_formation = df_filtered[
            (df_filtered['Formation_Status'] == 'NON') &
            (df_filtered['ENTRE_EN_VIGUEUR'] == 'OUI')
            ][['Type', 'NOR', 'Arrêté', 'Date de la prise en vigueur', 'Urgence']].copy()
        sans_formation.columns = ['Type', 'NOR', 'Arrêté', 'Entrée en vigueur', 'Urgence']
        if len(sans_formation) > 0:
            st.dataframe(sans_formation, width='stretch')
            st.warning(f"📚 **{len(sans_formation)} texte(s) entrés en vigueur sans formation**")
        else:
            st.success("✅ Toutes les formations sont réalisées !")

    with tab3:
        non_maj = df_filtered[df_filtered['Version_OK'] == 'NON'][
            ['Type', 'Fiche CEE révisée', 'VERSION ACTUELLE SUR GK', 'DERNIERE VERSION']
        ].copy()
        if len(non_maj) > 0:
            st.dataframe(non_maj, width='stretch')
            st.warning(f"🔄 **{len(non_maj)} fiche(s) avec version non à jour sur GREENKEE**")
        else:
            st.success("✅ Toutes les versions sont à jour !")

    with tab4:
        display_cols = [
            'Type', 'NOR', 'Arrêté', 'Date de publication',
            'Date de la prise en vigueur', 'ENTRE_EN_VIGUEUR',
            'RESPECT_INDICATEUR', 'Delai_Traitement', 'Delai_Application',
            'Formation_Status', 'Urgence'
        ]
        available_cols = [c for c in display_cols if c in df_filtered.columns]
        st.dataframe(df_filtered[available_cols], width='stretch')

    # === FOOTER ===
    st.markdown("---")
    st.markdown(
        f"<div style='text-align: center; color: #7f8c8d;'>"
        f"📊 Dashboard Veille Réglementaire CEE | GREEN ZONE | "
        f"Dernière mise à jour: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        f"</div>",
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()