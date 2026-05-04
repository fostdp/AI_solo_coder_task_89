from flask import Flask

app = Flask(__name__)

@app.route('/')
def index():
    return 'Hello, Flask is working!'

@app.route('/test')
def test():
    return 'Test route is working!'

if __name__ == '__main__':
    app.run(debug=False, host='127.0.0.1', port=5001)
