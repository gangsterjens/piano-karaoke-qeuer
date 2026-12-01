"""Shared CSS for the guest-facing app. Colors mirror .streamlit/config.toml."""

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Work+Sans:wght@400;500;600&display=swap');

html, body, [class*="st-"] { font-family: 'Work Sans', sans-serif; }

.pk-header { text-align: center; padding: 0.5rem 0 0.25rem; }
.pk-header h1 {
  font-family: 'Fraunces', serif;
  font-weight: 600;
  font-size: 2.1rem;
  margin: 0;
  color: #F3EBDD;
}
.pk-subtitle { color: #CBB6A8; font-size: 0.95rem; margin-top: 0.3rem; }

.pk-notice {
  background: rgba(201, 162, 75, 0.08);
  border: 1px solid rgba(201, 162, 75, 0.35);
  border-radius: 10px;
  padding: 0.9rem 1.1rem;
  font-size: 0.9rem;
  line-height: 1.55;
  color: #F3EBDD;
  margin-bottom: 1rem;
}

.pk-card {
  display: flex;
  align-items: center;
  gap: 0.85rem;
  padding: 0.55rem 0.1rem;
  border-bottom: 1px solid rgba(243, 235, 221, 0.08);
}
.pk-card img, .pk-card-art-fallback {
  width: 46px;
  height: 46px;
  border-radius: 8px;
  object-fit: cover;
  flex-shrink: 0;
}
.pk-card-art-fallback {
  background: linear-gradient(135deg, #3A1E2B, #2B1420);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.1rem;
}
.pk-card-text { min-width: 0; }
.pk-card-song {
  font-weight: 600;
  font-size: 0.97rem;
  color: #F3EBDD;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pk-card-artist {
  font-size: 0.85rem;
  color: #CBB6A8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pk-closed {
  text-align: center;
  padding: 3rem 1rem;
  color: #CBB6A8;
}
</style>
"""
