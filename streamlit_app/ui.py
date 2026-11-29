import streamlit as st

BASE_CSS = """
    .hero-box {
        background: linear-gradient(135deg, #0b4f6c 0%, #1481ba 60%, #17bebb 100%);
        padding: 1.75rem 2rem;
        border-radius: 14px;
        color: #ffffff;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.12);
    }
    .hero-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.18);
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        margin-bottom: 0.65rem;
    }
    .hero-title {
        font-size: 1.9rem;
        font-weight: 700;
        margin: 0 0 0.35rem 0;
        line-height: 1.2;
    }
    .hero-subtitle {
        font-size: 0.98rem;
        opacity: 0.94;
        margin: 0;
        max-width: 820px;
        line-height: 1.5;
    }
    .module-card {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.2);
        border-radius: 12px;
        padding: 1.15rem 1.25rem;
        height: 100%;
    }
    .module-card h4 {
        margin: 0 0 0.45rem 0;
        font-size: 1rem;
    }
    .module-card p {
        margin: 0;
        font-size: 0.92rem;
        opacity: 0.9;
        line-height: 1.45;
    }
    .highlight-value {
        font-size: 1.25rem;
        font-weight: 700;
        color: #1481ba;
        margin-top: 0.2rem;
    }
    .doc-badge {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 600;
        background: rgba(20, 129, 186, 0.15);
        color: #1481ba;
        margin-right: 0.4rem;
    }
"""


def aplicar_estilos(extra_css: str = "") -> None:
    st.markdown(f"<style>{BASE_CSS}\n{extra_css}</style>", unsafe_allow_html=True)


def render_hero(titulo: str, subtitulo: str, badge: str | None = None) -> None:
    badge_html = f'<div class="hero-badge">{badge}</div>' if badge else ""
    st.markdown(
        f"""
        <div class="hero-box">
            {badge_html}
            <div class="hero-title">{titulo}</div>
            <p class="hero-subtitle">{subtitulo}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### 🐠 AquaLife")
        st.caption("Sistema de soporte a decisiones · AquaSolutions (2026-2027)")


def render_footer() -> None:
    st.divider()
    st.caption("AquaSolutions · Departamento de Analítica de Datos · Bases de Datos 2026-2027")