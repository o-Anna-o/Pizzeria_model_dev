from gui import app
from journal import logger

if __name__ == "__main__":
    logger("app").info("Запуск приложения")
    app.run(debug=False,use_reloader=False,host="127.0.0.1",port=8050)

