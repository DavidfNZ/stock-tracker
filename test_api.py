import time
from app import app, init_db

init_db()
client = app.test_client()


def show(resp):
    try:
        return resp.status_code, resp.get_json()
    except Exception:
        return resp.status_code, resp.data.decode()


print("Initial GET:", show(client.get('/api/watchlist')))

# Try adding two symbols
r = client.post('/api/watchlist', json={'symbol': 'AAPL'})
print('Add AAPL:', show(r))

r = client.post('/api/watchlist', json={'symbol': 'MSFT'})
print('Add MSFT:', show(r))

print('After adds:', show(client.get('/api/watchlist')))

# Remove AAPL
r = client.delete('/api/watchlist/AAPL')
print('Delete AAPL:', r.status_code)

print('Final GET:', show(client.get('/api/watchlist')))

# Test import endpoint (importing MSFT again and a new symbol if available)
print('\nImport test:')
imp = client.post('/api/watchlist/import', json={'symbols': ['MSFT', 'AAPL', 'TSLA']})
print('Import:', show(imp))
print('After import:', show(client.get('/api/watchlist')))
