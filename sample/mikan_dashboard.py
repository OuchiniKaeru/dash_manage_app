# -*- coding: utf-8 -*-
import pandas as pd
import plotly.express as px
from dash import Dash, dcc, html, Input, Output

# 1. Load and process data
# ==============================================================================
# Define column names based on e-Stat file format
columns = [
    'cat01_code', 'cat01_name', 'cat02_code', 'cat02_name',
    'area_code', 'area_name', 'time_code', 'time_name',
    'unit', 'value'
]

# Load the dataset
try:
    df = pd.read_csv(
        'FEH_00500215_260201134625.csv',
        encoding='shift_jis',
        skiprows=12,
        header=None,
        names=columns
    )
except Exception as e:
    print(f"Error loading CSV: {e}")
    df = pd.DataFrame({col: [] for col in columns})

# Data cleaning and preparation
if not df.empty:
    df['value'] = pd.to_numeric(df['value'], errors='coerce')
    df.dropna(subset=['value'], inplace=True)
    df['year'] = df['time_name'].str.extract(r'(\d{4})').astype(int)
    df_harvest = df[(df['unit'] == 't') & (df['cat02_name'] == 'みかん')].copy()
    df_national = df_harvest[df_harvest['area_name'] == '全国'].copy()
    df_prefectures = df_harvest[df_harvest['area_name'] != '全国'].copy()
    prefecture_options = [{'label': pref, 'value': pref} for pref in sorted(df_prefectures['area_name'].unique())]
else:
    df_national = pd.DataFrame({'year': [], 'value': []})
    df_prefectures = pd.DataFrame({'year': [], 'value': [], 'area_name': []})
    prefecture_options = []

# 2. Create visualizations
# ==============================================================================
# Figure 1: National harvest volume over time
fig_national = px.line(
    df_national, x='year', y='value', title='全国のみかん収穫量の推移 (トン)',
    labels={'year': '年', 'value': '収穫量 (t)'}, markers=True
)

# Figure 2 & 4 data: Most recent year's harvest by prefecture
if not df_prefectures.empty:
    latest_year = df_prefectures['year'].max()
    df_latest_year = df_prefectures[df_prefectures['year'] == latest_year].sort_values('value', ascending=False)
    
    # Figure 2: Bar chart for top 15
    fig_prefectures_bar = px.bar(
        df_latest_year.head(15), x='area_name', y='value',
        title=f'{latest_year}年 都道府県別みかん収穫量 (上位15)',
        labels={'area_name': '都道府県', 'value': '収穫量 (t)'}
    )

    # Figure 4: Pie chart for top 5 + others
    top_5 = df_latest_year.head(5)
    other_value = df_latest_year.iloc[5:]['value'].sum()
    pie_data = pd.concat([top_5, pd.DataFrame([{'area_name': 'その他', 'value': other_value}])])
    fig_prefectures_pie = px.pie(
        pie_data, names='area_name', values='value',
        title=f'{latest_year}年 収穫量シェア (上位5 + その他)',
        hole=0.3
    )
else:
    latest_year = 'N/A'
    fig_prefectures_bar = {}
    fig_prefectures_pie = {}

# Style update for all figures
for fig in [fig_national, fig_prefectures_bar, fig_prefectures_pie]:
    if fig:
        fig.update_layout(plot_bgcolor='white', paper_bgcolor='white', font_color='#333')

# 3. Initialize the Dash App
# ==============================================================================
app = Dash(__name__)
app.title = 'みかん収穫量ダッシュボード'

# 4. Define the app layout
# ==============================================================================
app.layout = html.Div(style={'backgroundColor': '#f0f2f5', 'padding': '10px', 'fontFamily': 'sans-serif'}, children=[
    html.H1(
        children='🍊 日本のみかん収穫量ダッシュボード',
        style={'textAlign': 'center', 'color': '#ff6f00', 'marginBottom': '10px'}
    ),
    html.Div(
        children='政府統計の総合窓口(e-Stat)のデータを使用し、日本のみかん収穫量を可視化します。',
        style={'textAlign': 'center', 'color': '#555', 'marginBottom': '20px'}
    ),

    # Main container for the 4-quadrant layout
    html.Div(style={'display': 'flex', 'flexWrap': 'wrap'}, children=[
        # Top-Left Quadrant
        html.Div(style={'width': '50%', 'padding': '10px', 'boxSizing': 'border-box'}, children=[
            dcc.Graph(id='national-harvest-trend', figure=fig_national)
        ]),
        
        # Top-Right Quadrant
        html.Div(style={'width': '50%', 'padding': '10px', 'boxSizing': 'border-box'}, children=[
            dcc.Graph(id='prefecture-bar-chart', figure=fig_prefectures_bar)
        ]),

        # Bottom-Left Quadrant
        html.Div(style={'width': '50%', 'padding': '10px', 'boxSizing': 'border-box'}, children=[
            html.H4('都道府県別の詳細分析', style={'textAlign': 'center', 'color': '#333'}),
            html.Label('都道府県を選択してください:', style={'fontWeight': 'bold', 'marginLeft': '20px'}),
            dcc.Dropdown(
                id='prefecture-dropdown',
                options=prefecture_options,
                value=prefecture_options[0]['value'] if prefecture_options else None,
                style={'marginTop': '5px', 'marginBottom': '10px', 'padding': '0 15px'}
            ),
            dcc.Graph(id='prefecture-harvest-trend')
        ]),

        # Bottom-Right Quadrant
        html.Div(style={'width': '50%', 'padding': '10px', 'boxSizing': 'border-box'}, children=[
            dcc.Graph(id='prefecture-pie-chart', figure=fig_prefectures_pie)
        ]),
    ])
])

# 5. Define callbacks for interactivity
# ==============================================================================
@app.callback(
    Output('prefecture-harvest-trend', 'figure'),
    Input('prefecture-dropdown', 'value')
)
def update_prefecture_graph(selected_prefecture):
    if not selected_prefecture or df_prefectures.empty:
        return {}
        
    df_filtered = df_prefectures[df_prefectures['area_name'] == selected_prefecture]
    
    fig = px.line(
        df_filtered, x='year', y='value',
        title=f'{selected_prefecture}の収穫量推移',
        labels={'year': '年', 'value': '収穫量 (t)'}, markers=True
    )
    fig.update_layout(plot_bgcolor='white', paper_bgcolor='white', font_color='#333')
    return fig

# 6. Run the app
# ==============================================================================
if __name__ == '__main__':
    app.run(debug=True)

