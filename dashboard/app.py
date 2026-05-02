"""
Interactive Engineer Dashboard for Ferrari 499P Endurance Tool.
Provides real-time visualization of telemetry, strategy, and reliability metrics.
Ensures ASCII-safe outputs and calculated data-driven insights.
"""

import os
import sys
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import dash
from dash import dcc, html, Input, Output, dash_table
import dash_bootstrap_components as dbc
from sqlalchemy import func

# Ensure parent directory is in path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# pylint: disable=wrong-import-position
from database.db_handler import db_session, SessionData, LapData, TelemetryAnomaly  # noqa: E402
from analysis.strategy_engine import calculate_pit_window  # noqa: E402

# Initialize app with suppression enabled to handle dynamic tab content
app = dash.Dash(
    __name__,
    external_stylesheets=[dbc.themes.DARKLY],
    suppress_callback_exceptions=True
)
app.title = "Ferrari 499P Endurance Tool"


# --- Data Fetchers ---

def get_latest_session_id():
    """Finds the latest session ID that has lap data."""
    with db_session() as db:
        # Priority 1: Highest session ID that actually has laps
        session_id = db.query(func.max(LapData.session_id)).scalar()
        if session_id:
            return int(session_id)

        # Priority 2: Latest session record
        session = db.query(SessionData).order_by(SessionData.id.desc()).first()
        return int(session.id) if session else None


def fetch_laps(session_id: int) -> pd.DataFrame:
    """Fetches lap data from SQLite using explicit column mapping."""
    if session_id is None:
        return pd.DataFrame()
    with db_session() as db:
        laps = db.query(LapData).filter_by(session_id=session_id).all()
        if not laps:
            return pd.DataFrame()
        return pd.DataFrame([{
            'driver': str(lap.driver_number),
            'lap': int(lap.lap_number),
            'lap_time': float(lap.lap_time_seconds) if lap.lap_time_seconds else None,
            's1': float(lap.sector1_time) if lap.sector1_time else None,
            's2': float(lap.sector2_time) if lap.sector2_time else None,
            's3': float(lap.sector3_time) if lap.sector3_time else None,
            'stint': int(lap.stint) if lap.stint else None,
            'compound': str(lap.compound),
            'pit_in': bool(lap.is_pit_in_lap),
            'pit_out': bool(lap.is_pit_out_lap)
        } for lap in laps])


def fetch_anomalies(session_id: int) -> pd.DataFrame:
    """Fetches FMEA anomalies from SQLite."""
    if session_id is None:
        return pd.DataFrame()
    with db_session() as db:
        anomalies = db.query(TelemetryAnomaly).filter_by(session_id=session_id).all()
        if not anomalies:
            return pd.DataFrame()
        return pd.DataFrame([{
            'severity': str(a.severity),
            'driver': str(a.driver_number),
            'lap': int(a.lap_number) if a.lap_number else None,
            'type': str(a.anomaly_type),
            'desc': str(a.description)
        } for a in anomalies])


# --- Layout Helper ---

def _create_kpi_card(title, value, text_class=""):
    """Creates a standard KPI card for the dashboard."""
    return dbc.Col(
        dbc.Card(
            dbc.CardBody([
                html.H5(title),
                html.H2(value, className=text_class)
            ]),
            color="dark",
            outline=True
        )
    )


# --- Layout ---

app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H2(
            "Ferrari 499P Endurance Data Intelligence",
            className="text-center text-danger mt-4 mb-2"
        ))
    ]),

    # Actionable Insights Engine Panel
    dbc.Row([
        dbc.Col(
            dbc.Card(
                dbc.CardBody([
                    html.H5("Actionable Insights Engine", className="card-title text-warning"),
                    dcc.Loading(
                        id="loading-insights",
                        type="circle",
                        children=html.Div(id="insights-panel")
                    )
                ]), color="dark", outline=True
            ), className="mb-4"
        )
    ]),

    dcc.Tabs(id="tabs", value='tab-fmea', children=[
        dcc.Tab(
            label='Reliability Monitor (FMEA)',
            value='tab-fmea',
            style={'backgroundColor': '#222', 'color': 'white'},
            selected_style={'backgroundColor': '#E32636', 'color': 'white'}
        ),
        dcc.Tab(
            label='Live Session Overview',
            value='tab-overview',
            style={'backgroundColor': '#222', 'color': 'white'},
            selected_style={'backgroundColor': '#E32636', 'color': 'white'}
        ),
        dcc.Tab(
            label='Tyre Strategy',
            value='tab-strategy',
            style={'backgroundColor': '#222', 'color': 'white'},
            selected_style={'backgroundColor': '#E32636', 'color': 'white'}
        ),
        dcc.Tab(
            label='Head-to-Head',
            value='tab-h2h',
            style={'backgroundColor': '#222', 'color': 'white'},
            selected_style={'backgroundColor': '#E32636', 'color': 'white'}
        ),
    ]),

    dcc.Loading(
        id="loading-content",
        type="circle",
        children=html.Div(id='tabs-content', className="mt-4")
    )
], fluid=True)


# --- Callback Helpers ---

def _get_pace_insight(df_clean):
    """Calculates pace delta insight."""
    for comp in df_clean['compound'].unique():
        comp_df = df_clean[df_clean['compound'] == comp]
        if '16' in comp_df['driver'].values and '55' in comp_df['driver'].values:
            p16 = comp_df[comp_df['driver'] == '16']['lap_time'].mean()
            p55 = comp_df[comp_df['driver'] == '55']['lap_time'].mean()
            diff = p55 - p16
            return html.Li(
                f"Car 55 averaged {abs(diff):.3f}s "
                f"{'slower' if diff > 0 else 'faster'} per lap on {comp} vs Car 16"
            )
    return None


def _get_deg_insights(df_clean):
    """Calculates tyre degradation insights."""
    insights = []
    for driver in ['16', '55']:
        d_df = df_clean[df_clean['driver'] == driver]
        if not d_df.empty:
            hard_stint = d_df[d_df['compound'] == 'HARD']
            target_df = hard_stint if not hard_stint.empty else \
                d_df[d_df['stint'] == d_df['stint'].max()]

            if len(target_df) > 3:
                x_vals = target_df['lap'] - target_df['lap'].min()
                y_vals = target_df['lap_time']
                slope, _ = np.polyfit(x_vals, y_vals, 1)
                comp_name = target_df['compound'].iloc[0]
                insights.append(html.Li(
                    f"Car {driver} {comp_name} tyre degradation: "
                    f"{slope:.2f}s/lap over {len(target_df)} laps"
                ))
    return insights


# --- Main Callbacks ---

@app.callback(
    Output('insights-panel', 'children'),
    Input('tabs', 'value')
)
def update_insights(_):
    """Generates specific, calculated insights."""
    session_id = get_latest_session_id()
    if session_id is None:
        return html.P("No session data detected. Please trigger ingestion.")

    df = fetch_laps(session_id)
    if df.empty:
        return html.P("No lap data detected for current session ID.")

    df_clean = df.dropna(subset=['lap_time', 'compound'])
    insights = []

    pace_insight = _get_pace_insight(df_clean)
    if pace_insight:
        insights.append(pace_insight)

    insights.extend(_get_deg_insights(df_clean))

    p16 = calculate_pit_window(session_id, '16')
    p55 = calculate_pit_window(session_id, '55')
    insights.append(html.Li(f"Optimal pit window: Car 16 {p16} | Car 55 {p55}"))

    return html.Ul(insights)


def _render_fmea_tab(session_id):
    """Renders the Reliability Monitor tab."""
    anomalies_df = fetch_anomalies(session_id)
    laps_df = fetch_laps(session_id)

    total_anomalies = len(anomalies_df)
    crit_anomalies = len(anomalies_df[anomalies_df['severity'] == 'CRITICAL'])
    total_laps = len(laps_df)
    comp_pct = max(0, ((total_laps - crit_anomalies) / total_laps) * 100) if total_laps > 0 else 0

    kpi_row = dbc.Row([
        _create_kpi_card("Total Anomalies", total_anomalies),
        _create_kpi_card("Critical Count", crit_anomalies, "text-danger"),
        _create_kpi_card("Data Completeness", f"{comp_pct:.1f}%", "text-success"),
    ], className="mb-4")

    return html.Div([
        kpi_row,
        dbc.Row([
            dbc.Col([
                html.Label("Filter by Severity:"),
                dcc.Dropdown(
                    id='fmea-filter',
                    options=[{'label': i, 'value': i} for i in
                             ['ALL', 'CRITICAL', 'WARNING', 'INFO']],
                    value='ALL', style={'color': 'black'}
                ),
            ], width=4)
        ], className="mb-3"),
        html.Div(id='fmea-cards-container'),
        dcc.Store(id='fmea-data', data=anomalies_df.to_json(orient='split'))
    ])


def _render_overview_tab(session_id):
    """Renders the Live Session Overview tab."""
    df = fetch_laps(session_id)
    if df.empty:
        return html.Div("Telemetry data unavailable for this session.")

    max_lap = int(df['lap'].max()) if not df['lap'].empty else 53

    return html.Div([
        dbc.Row([
            dbc.Col([
                html.Label("Select Driver:"),
                dcc.Dropdown(
                    id='overview-driver-filter',
                    options=[{'label': 'Both (16 & 55)', 'value': 'BOTH'},
                             {'label': 'Car 16', 'value': '16'},
                             {'label': 'Car 55', 'value': '55'}],
                    value='BOTH', style={'color': 'black'}
                )
            ], width=4),
            dbc.Col([
                html.Label("Lap Range:"),
                dcc.RangeSlider(
                    id='overview-lap-slider',
                    min=1, max=max_lap, step=1,
                    value=[1, max_lap],
                    marks={i: str(i) for i in range(1, max_lap + 1, 10)}
                )
            ], width=8)
        ], className="mb-4"),
        dcc.Graph(id='overview-graph'),
        dcc.Store(id='overview-data', data=df.to_json(orient='split'))
    ])


def _render_strategy_tab(session_id):
    """Renders the Tyre Strategy tab."""
    df = fetch_laps(session_id)
    if df.empty:
        return html.Div("Strategy data unavailable.")

    df_clean = df[(~df['pit_in']) & (~df['pit_out'])].dropna(subset=['lap_time'])
    color_map = {'SOFT': 'red', 'MEDIUM': 'yellow', 'HARD': 'white', 'UNKNOWN': 'gray'}

    fig = px.scatter(
        df_clean, x='lap', y='lap_time', color='compound', facet_col='driver',
        title='Tyre Performance Degradation', color_discrete_map=color_map
    )

    rec_16 = calculate_pit_window(session_id, '16')
    if rec_16 and "Lap" in rec_16:
        try:
            lrange = rec_16.split("Lap ")[1].split(" ")[0]
            start, end = map(int, lrange.split("-"))
            fig.add_vrect(
                x0=start, x1=end, fillcolor="rgba(0,255,0,0.1)", layer="below",
                line_width=0, annotation_text="Pit Window", annotation_position="top left"
            )
        except (ValueError, IndexError):
            pass

    fig.update_layout(template='plotly_dark')

    stint_info = []
    for driver in ['16', '55']:
        d_laps = df_clean[df_clean['driver'] == driver]
        for stint in sorted(d_laps['stint'].unique()):
            s_laps = d_laps[d_laps['stint'] == stint]
            if not s_laps.empty:
                comp = s_laps['compound'].iloc[0]
                lap_count = len(s_laps)
                stint_info.append(html.Li(f"Car {driver} - Stint {stint}: {comp} ({lap_count} laps)"))

    return html.Div([
        dbc.Row([
            dbc.Col(dbc.Card(dbc.CardBody([html.H5("Stint Metrics"), html.Ul(stint_info)])), width=4),
            dbc.Col(dbc.Card(dbc.CardBody([
                html.H5("Pit Strategy Recommendations"),
                html.P(f"Car 16: {rec_16}"),
                html.P(f"Car 55: {calculate_pit_window(session_id, '55')}")
            ])), width=8),
        ], className="mb-4"),
        dcc.Graph(figure=fig)
    ])


def _render_h2h_tab(session_id):
    """Renders the Head-to-Head tab."""
    df = fetch_laps(session_id)
    if df.empty:
        return html.Div("Comparison data unavailable.")

    df_clean = df.dropna(subset=['lap_time', 's1', 's2', 's3'])
    pivot_df = df_clean.pivot(index='lap', columns='driver', values='lap_time').dropna()

    if '16' in pivot_df.columns and '55' in pivot_df.columns:
        pivot_df['delta'] = pivot_df['55'] - pivot_df['16']
        fig_delta = go.Figure()
        fig_delta.add_trace(go.Bar(
            x=pivot_df.index, y=pivot_df['delta'],
            marker_color=['red' if val > 0 else 'yellow' for val in pivot_df['delta']]
        ))
        fig_delta.update_layout(
            title="Pace Delta (Positive = Car 16 Faster)",
            template="plotly_dark", yaxis_title="Delta (s)"
        )
    else:
        fig_delta = go.Figure().update_layout(
            title="Insufficient overlapping laps for delta calculation.",
            template="plotly_dark"
        )

    sector_means = df_clean.groupby('driver')[['s1', 's2', 's3']].mean().reset_index().round(3)
    table = dash_table.DataTable(
        data=sector_means.to_dict('records'),
        columns=[{'name': i.upper(), 'id': i} for i in sector_means.columns],
        style_header={'backgroundColor': '#E32636', 'color': 'white', 'fontWeight': 'bold'},
        style_data={'backgroundColor': '#222', 'color': 'white'},
        style_table={'width': '100%'}
    )

    return html.Div([
        dbc.Row([dbc.Col(dcc.Graph(figure=fig_delta), width=12)], className="mb-4"),
        dbc.Row([dbc.Col(html.Div([html.H5("Performance: Average Sector Times (s)"), table]), width=12)])
    ])


@app.callback(
    Output('tabs-content', 'children'),
    Input('tabs', 'value')
)
def render_content(tab):
    """Renders the content for the selected tab."""
    session_id = get_latest_session_id()
    if session_id is None:
        return html.Div("No active session found. Ensure ingestion.py has been executed.")

    renderers = {
        'tab-fmea': _render_fmea_tab,
        'tab-overview': _render_overview_tab,
        'tab-strategy': _render_strategy_tab,
        'tab-h2h': _render_h2h_tab
    }

    if tab in renderers:
        return renderers[tab](session_id)
    return html.Div("Invalid Tab Selection")


# --- Secondary Callbacks ---

@app.callback(
    Output('fmea-cards-container', 'children'),
    [Input('fmea-filter', 'value'), Input('fmea-data', 'data')]
)
def update_fmea_cards(filter_val, json_data):
    """Filters and renders FMEA anomaly cards."""
    if not json_data:
        return html.Div()
    try:
        df = pd.read_json(json_data, orient='split')
    except (ValueError, TypeError):
        return html.Div("Error parsing anomaly data.")

    if filter_val and filter_val != 'ALL':
        df = df[df['severity'] == filter_val]

    def get_color(sev):
        return {'CRITICAL': 'danger', 'WARNING': 'warning'}.get(sev, 'info')

    cards = []
    for _, row in df.iterrows():
        header_text = f"{row['severity']} - Car {row['driver']} Lap {row['lap']}"
        cards.append(dbc.Card([
            dbc.CardHeader(header_text),
            dbc.CardBody([
                html.H5(row['type'], className="card-title"),
                html.P(row['desc'], className="card-text")
            ])
        ], color=get_color(row['severity']), inverse=True, className="mb-2"))

    summary = df.groupby('severity').size().reset_index(name='count') if not df.empty else \
        pd.DataFrame(columns=['severity', 'count'])
    fig = px.pie(
        summary, values='count', names='severity', title='FMEA Distribution',
        color='severity',
        color_discrete_map={'CRITICAL': 'red', 'WARNING': 'orange', 'INFO': 'blue'}
    )
    fig.update_layout(template='plotly_dark')

    return dbc.Row([
        dbc.Col(html.Div(cards, style={'maxHeight': '500px', 'overflowY': 'scroll'}), width=6),
        dbc.Col(dcc.Graph(figure=fig), width=6)
    ])


@app.callback(
    Output('overview-graph', 'figure'),
    [Input('overview-driver-filter', 'value'),
     Input('overview-lap-slider', 'value'),
     Input('overview-data', 'data')]
)
def update_overview_graph(driver_val, lap_range, json_data):
    """Updates session graph."""
    if not json_data:
        return go.Figure()
    try:
        df = pd.read_json(json_data, orient='split')
    except (ValueError, TypeError):
        return go.Figure()

    df_clean = df.dropna(subset=['lap_time'])
    if driver_val and driver_val != 'BOTH':
        df_clean = df_clean[df_clean['driver'].astype(str) == str(driver_val)]

    if lap_range:
        df_clean = df_clean[
            (df_clean['lap'] >= lap_range[0]) & (df_clean['lap'] <= lap_range[1])
        ]

    fig = px.line(df_clean, x='lap', y='lap_time', color='driver',
                  title='Telemetry: Lap Time Evolution')

    if not df_clean.empty:
        fastest_idx = df_clean['lap_time'].idxmin()
        fastest = df_clean.loc[fastest_idx]
        fig.add_annotation(
            x=fastest['lap'], y=fastest['lap_time'],
            text="Fastest Lap", showarrow=True, arrowhead=1
        )

    fig.update_layout(template='plotly_dark')
    return fig


if __name__ == '__main__':
    app.run_server(debug=True, port=8050)
