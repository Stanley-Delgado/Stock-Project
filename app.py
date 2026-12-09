import ast, shutil

with open("bisonpulse_app.py", "r", encoding="utf-8") as f:
    src = f.read()

old_input_css = '''        /* Dark-Mode Inputs, Selectboxes & Multiselect */
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"],
        div[data-baseweb="select"] > div {
            background-color: #0F172A !important;
            border-color: #334155 !important;
            color: #F8FAFC !important;
        }
        div[data-baseweb="input"] input,
        div[data-baseweb="base-input"] input,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] span {
            color: #F8FAFC !important;
            -webkit-text-fill-color: #F8FAFC !important;
        }
        div[data-baseweb="input"] input::placeholder {
            color: #94A3B8 !important;
            -webkit-text-fill-color: #94A3B8 !important;
        }
        div[data-baseweb="select"] svg {
            fill: #CBD5E1 !important;
            color: #CBD5E1 !important;
        }'''

new_input_css = '''        /* Dark-Mode Inputs, Selectboxes & Multiselect (no harsh white boxes) */
        div[data-baseweb="input"],
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"],
        div[data-baseweb="base-input"] > div,
        div[data-testid="stTextInput"] input,
        div[data-testid="stNumberInput"] input,
        div[data-baseweb="select"] > div,
        div[data-baseweb="select"] [data-baseweb="select"] > div {
            background-color: #0F172A !important;
            background: #0F172A !important;
            border-color: #2B3A52 !important;
            color: #CBD5E1 !important;
        }
        div[data-baseweb="input"] input,
        div[data-baseweb="base-input"] input,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] div {
            background-color: transparent !important;
            color: #CBD5E1 !important;
            -webkit-text-fill-color: #CBD5E1 !important;
        }
        div[data-baseweb="input"] input::placeholder,
        div[data-baseweb="base-input"] input::placeholder {
            color: #7E8FA6 !important;
            -webkit-text-fill-color: #7E8FA6 !important;
        }
        div[data-baseweb="select"] svg {
            fill: #94A3B8 !important;
            color: #94A3B8 !important;
        }
        /* Soften bright white metric delta pills & button text */
        div[data-testid="stMetricDelta"] > div {
            background-color: #131E33 !important;
            border: 1px solid #263652 !important;
            color: #B8C7DC !important;
        }
        div[data-testid="stMetricDelta"] span,
        div[data-testid="stMetricDelta"] svg {
            color: #B8C7DC !important;
            fill: #B8C7DC !important;
        }'''

assert old_input_css in src, "old_input_css not found"
src = src.replace(old_input_css, new_input_css, 1)

ast.parse(src)
with open("bisonpulse_app.py", "w", encoding="utf-8") as f:
    f.write(src)
shutil.copyfile("bisonpulse_app.py", "app.py")

print("Updated bisonpulse_app.py & app.py to remove harsh white input/pill backgrounds!")