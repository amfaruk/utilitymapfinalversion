from flask import Flask, jsonify, request, render_template, send_from_directory
import psycopg2
from psycopg2 import sql, errors
import json
import os
from flask_cors import CORS

# Get the current directory
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__, template_folder='template')
CORS(app)

# Set static folder to your output folder
app.static_folder = 'C:/Users/THE BEST ONE/OneDrive/Documents/shapefiles_project/outputs'

# Database configuration
DB_CONFIG = {
    'dbname': 'utility_map_db',
    'user': 'postgres',
    'password': 'fnahkkn4689',
    'host': 'localhost'
}

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)

@app.route('/')
def index():
    return render_template('map_for_test.html')

# Add this route to serve static files (icons)
@app.route('/static/<path:filename>')
def serve_static(filename):
    return send_from_directory(app.static_folder, filename)

@app.route('/api/layers', methods=['GET'])
def get_layers():
    layers = {
        '132kv': {'name': '132kV Lines', 'geojson': '132kv.geojson', 'table': 'power_lines_132'},
        '230kv': {'name': '230kV Lines', 'geojson': '230kv.geojson', 'table': 'power_lines_230'},
        '400kv': {'name': '400kV Lines', 'geojson': '400kv.geojson', 'table': 'power_lines_400'},
        '500kv': {'name': '500kV Lines', 'geojson': '500kv.geojson', 'table': 'power_lines_500'},
        'airports': {'name': 'Airports', 'geojson': 'Airports.geojson', 'table': 'airports'},
        'roads': {'name': 'Express Roads', 'geojson': 'Existing_Express_Road.geojson', 'table': 'roads'},
        'telecom': {'name': 'telecom', 'geojson': 'telecom.geojson', 'table': 'telecom'},
        'mv': {'name': 'MV Lines', 'geojson': 'MV.geojson', 'table': 'mv_lines'},
        #'Electric_Tower': {'name': 'Electric_Tower', 'geojson': 'Electric_Tower.geojson', 'table': 'Electric_Tower'},
        'Power_Plants': {'name': 'Power_Plants', 'geojson': 'Power_Plants.geojson', 'table': 'Power_Plants'},
        'Sub_Station': {'name': 'Sub_Station', 'geojson': 'Sub_Station.geojson', 'table': 'Sub_Station'},
        'Railway': {'name': 'Railway', 'geojson': 'Railway.geojson', 'table': 'Railway'},
        'Railway_Substation': {'name': 'Railway_Substation', 'geojson': 'Railway_Substation.geojson', 'table': 'Railway_Substation'},
        'Asphalt': {'name': 'Asphalt', 'geojson': 'Asphalt.geojson', 'table': 'Asphalt'},
        'Transformer': {'name': 'Transformer', 'geojson': 'Transformer.geojson', 'table': 'transformer'},
       # 'ethiopia_regions': {'name': 'Ethiopian Regions (ADM1)', 'geojson': 'geoBoundaries-ETH-ADM1_simplified.geojson', 'table': 'boundaries'},
        'ethiopia_zones': {'name': 'Ethiopian Zones (ADM2)', 'geojson': 'geoBoundaries-ETH-ADM2_simplified.geojson', 'table': 'boundaries'},
        'ethiopia_woredas': {'name': 'Ethiopian Woredas (ADM3)', 'geojson': 'geoBoundaries-ETH-ADM3_simplified.geojson', 'table': 'boundaries'}
    }
    response = jsonify(layers)
    response.headers['Content-Type'] = 'application/json; charset=utf-8'
    return response

@app.route('/api/geojson/<filename>', methods=['GET'])
def serve_geojson(filename):
    try:
        file_path = os.path.join(app.static_folder, filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        with open(file_path) as f:
            geojson_data = json.load(f)
        return jsonify(geojson_data)
    except FileNotFoundError:
        return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/search', methods=['GET'])
def search():
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({'error': 'Empty query'}), 400
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        results = []
        
        # Search all tables for any matching property
        tables = {
            'airports': 'airports',
            'roads': 'roads',
            '132kv': 'power_lines_132',
            '230kv': 'power_lines_230',
            '400kv': 'power_lines_400',
            '500kv': 'power_lines_500',
            'telecom': 'telecom',
            'mv':'mv_lines',
            #'Electric_Tower': 'Electric_Tower',
            'Power_Plants': 'Power_Plants',
            'Sub_Station': 'Sub_Station',
            'Asphalt': 'Asphalt',
            'Railway': 'Railway',
            'Railway_substation': 'Railway_Substation',
            'Transformer':'transformer'
        }
        
        for layer_id, table_name in tables.items():
            # Get column names to search, excluding the geometry column
            cur.execute(sql.SQL("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = %s
            """), [table_name])
            columns_to_search = [row[0] for row in cur.fetchall() if row[0] != 'geom']
            
            # Skip this table if it has no searchable columns
            if not columns_to_search:
                continue

            # Build search conditions for all columns
            conditions = [sql.SQL("CAST({} AS text) ILIKE %s").format(sql.Identifier(col)) for col in columns_to_search]
            params = [f"%{query}%"] * len(conditions)

            # Build the SELECT statement for columns to return
            select_columns_clause = sql.SQL(', ').join(map(sql.Identifier, columns_to_search))
            
            # Execute search query
            query_sql = sql.SQL("""
                SELECT {}, ST_AsGeoJSON(ST_Transform(geom, 4326)) as geojson,
                        ST_X(ST_Centroid(ST_Transform(geom, 4326))) as lon,
                        ST_Y(ST_Centroid(ST_Transform(geom, 4326))) as lat
                FROM {}
                WHERE {}
                LIMIT 20
            """).format(
                select_columns_clause,
                sql.Identifier(table_name),
                sql.SQL(' OR ').join(conditions)
            )
            
            cur.execute(query_sql, params)
            
            for record in cur.fetchall():
                properties = {}
                for i, col in enumerate(columns_to_search):
                    properties[col] = record[i]
                
                results.append({
                    'type': layer_id,
                    'properties': properties,
                    'geojson': json.loads(record[-3]),
                    'lon': record[-2],
                    'lat': record[-1]
                })
        
        return jsonify({'results': results})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if 'cur' in locals(): cur.close()
        if 'conn' in locals(): conn.close()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)