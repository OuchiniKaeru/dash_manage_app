# sample_dash.py
from dash import Dash, html

def create_dash_app():
    app = Dash(
        __name__,
        suppress_callback_exceptions=True,
    )

    app.layout = html.Div([
        html.H1("My Uploaded BI Dashboard"),
        html.P("データ可視化ここに実装"),
    ])

    return app

if __name__ == "__main__":
    # 管理UIから port を渡す
    create_dash_app().run(host="0.0.0.0", port=8003)