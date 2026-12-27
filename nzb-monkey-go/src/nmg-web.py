import base64
import os
import subprocess
import time
from collections import deque

import streamlit as st

MAX_LOG_LINES = 20
MAX_LOG_CHARS = 20_000
LOG_REFRESH_SECONDS = 0.5


def _append_log_line(log_lines, output_line, current_chars):
    """Keep only a bounded tail of subprocess output for the UI."""
    if len(output_line) > MAX_LOG_CHARS:
        log_lines.clear()
        output_line = output_line[-MAX_LOG_CHARS:]
        current_chars = 0

    log_lines.append(output_line)
    current_chars += len(output_line)

    while len(log_lines) > MAX_LOG_LINES or current_chars > MAX_LOG_CHARS:
        current_chars -= len(log_lines.popleft())

    return current_chars


def get_base64_img(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


st.set_page_config(page_title="NZB-Monkey-Go Web UI", page_icon="🐒", layout="wide")

# Tabs definieren
tab1, tab2 = st.tabs(["🚀 Process Links", "⚙️ Configuration"])

# --- TAB 1: LINKS VERARBEITEN ---
with tab1:
    try:
        img_data = get_base64_img("/usr/src/app/icon.png")

        st.markdown(
            f"""
            <div style="display: flex; align-items: center; margin-bottom: 20px;">
                <img src="data:image/png;base64,{img_data}" style="width: 55px; height: 55px; margin-right: 15px; border-radius: 8px;">
                <h1 style="margin: 0; padding: 0; line-height: 1;">NZB-Monkey-Go</h1>
            </div>
            """,
            unsafe_allow_html=True,
        )
    except FileNotFoundError:
        st.title("🐒 NZB-Monkey-Go")  # Fallback falls Bild fehlt

    mode = st.radio("Select Mode:", ("Standard", "Direct Search"), horizontal=True)
    script = "/usr/bin/n.sh" if mode == "Standard" else "/usr/bin/nd.sh"

    links = st.text_area(
        "Paste your NZB-Links here:", height=150, placeholder="nzblnk:..."
    )

    if st.button("Start Processing"):
        if links.strip():
            link_list = [link.strip() for link in links.splitlines() if link.strip()]

            for i, line in enumerate(link_list):
                st.markdown(f"### 📦 Processing {i + 1}/{len(link_list)}")

                # Container für die Live-Ausgabe
                console_header = st.empty()
                console_output = st.empty()

                # Subprocess mit Popen starten, um den Stream abzugreifen
                process = subprocess.Popen(
                    [script, line],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )

                # Live-Logging Loop (UI-Updates begrenzen, Stream vollständig leeren)
                console_output.code("Initializing...")
                log_lines = deque()
                log_chars = 0
                last_render = 0.0

                for output_line in iter(process.stdout.readline, ""):
                    log_chars = _append_log_line(log_lines, output_line, log_chars)
                    now = time.monotonic()
                    if now - last_render >= LOG_REFRESH_SECONDS:
                        console_output.code("".join(log_lines))
                        last_render = now

                process.stdout.close()
                return_code = process.wait()
                # Letzte Ausgabe auch anzeigen, wenn seit dem letzten Update
                # weniger als LOG_REFRESH_SECONDS vergangen sind.
                console_output.code("".join(log_lines) or "(No output)")

                if return_code == 0:
                    st.success(f"Finished: {line[:50]}...")
                else:
                    st.error(f"Failed with Exit Code {return_code}")

                st.divider()
        else:
            st.warning("Please enter at least one link.")

# --- TAB 2: CONFIGURATION EDITOR ---
with tab2:
    st.title("📝 Config Editor")

    configs = {
        "Standard Config": "/config/nzb-monkey-go.conf",
        "Direct Search Config": "/config/nzb-monkey-go_direct.conf",
    }

    selected_cfg = st.selectbox("Select file to edit:", list(configs.keys()))
    file_path = configs[selected_cfg]

    if os.path.exists(file_path):
        with open(file_path, "r") as f:
            content = f.read()

        new_content = st.text_area(f"Editing {file_path}:", value=content, height=200)

        if st.button("Save Configuration"):
            try:
                with open(file_path, "w") as f:
                    f.write(new_content)
                st.success(f"Successfully saved to {file_path}!")
            except OSError as e:
                st.error(f"Error saving file: {e}")
    else:
        st.error(f"File not found: {file_path}")
