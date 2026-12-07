# IA Next renderer: Chromium for the prototype design review (plan P5). No secrets, no data, no internet route;
# see app.py and ia-next.compose.yml (internal network ia-next-render, no published port).
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
RUN pip install --no-cache-dir fastapi==0.115.12 uvicorn==0.34.2 playwright==1.56.0 python-pptx==1.0.2 "lxml>=5.0.0" \
    fonttools==4.55.3 \
 && python -m playwright install --with-deps chromium \
 && chmod -R a+rX /ms-playwright
WORKDIR /app
COPY app.py diagrams.py theme_fonts.py ./
# (3 Dec; 5 Dec IA Next Local's own) the diagram engine and editable PowerPoint exporter, with their fonts and Mermaid,
# and the design system they read beside them (render/diagrams.py). scripts/setup_native_render.sh installs the same.
COPY engine ./engine
COPY design-system ./design-system
# (5 Dec) the Hallmark theme faces as TrueType, so a themed PowerPoint embeds its own faces (render/theme_fonts.py);
# the web fonts come from ia_next/fonts through the compose build context "themefonts", one copy in the repo
RUN pip install --no-cache-dir brotli==1.1.0
COPY --from=themefonts themes.json /tmp/theme-src/themes.json
COPY --from=themefonts themes /tmp/theme-src/themes
RUN python theme_fonts.py build /tmp/theme-src /app/theme-fonts && rm -rf /tmp/theme-src
RUN useradd --create-home --uid 10002 render
USER render
EXPOSE 9500
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "9500"]
