from dash import Dash, html

def create_dash_app():
    app = Dash(__name__)
    app.layout = html.Div([
        html.H1("Finance Dashboard"),
        html.P("財務BIアプリです")
    ])
    return app

if __name__ == "__main__":
    # 管理UIから port を渡す
    create_dash_app().run(host="0.0.0.0", port=8001)
