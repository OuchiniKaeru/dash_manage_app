# app.py

import dash
from dash import html, dcc
from dash.dependencies import Input, Output
import plotly.express as px
import pandas as pd
import numpy as np

app = dash.Dash(__name__)

# サンプルデータの作成
np.random.seed(0)
x = np.linspace(0, 10, 100)
y = np.sin(x) + np.random.randn(100) * 0.5
df = pd.DataFrame({'x': x, 'y': y})

app.layout = html.Div([
    html.H1("スライダーでデータポイントを選択"),

    dcc.Slider(
        id='point-slider',
        min=10,
        max=100,
        step=10,
        value=50,
        marks={i: str(i) for i in range(10, 101, 10)}
    ),

    dcc.Graph(id='scatter-plot')
])

@app.callback(
    Output('scatter-plot', 'figure'),
    [Input('point-slider', 'value')]
)
def update_scatter(n_points):
    """
    スライダーで選択したデータポイント数に基づいて散布図を更新します。

    Parameters:
    n_points (int): 選択されたデータポイント数

    Returns:
    plotly.graph_objs._figure.Figure: 更新された散布図の図
    """
    filtered_df = df.head(n_points)
    fig = px.scatter(filtered_df, x='x', y='y', title=f'最初の {n_points} データポイント')
    return fig

if __name__ == '__main__':
    app.run(port=8008, debug=True)
