import os


def config():
    connection = {"hosts": os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")}

    username = os.getenv("ELASTICSEARCH_USERNAME")
    password = os.getenv("ELASTICSEARCH_PASSWORD")
    if username and password:
        connection["basic_auth"] = (username, password)

    return connection
