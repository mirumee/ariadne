from http import HTTPStatus

from flask import Flask, jsonify, request

from ariadne import graphql_sync, make_executable_schema
from ariadne.explorer import ExplorerGraphiQL

schema = make_executable_schema(
    """
    type Query {
        hello: String!
        notNull: String!
        echo(text: String!): String
    }
    """
)


app = Flask(__name__)
app.config.update(
    {
        "TESTING": True,
    }
)


explorer = ExplorerGraphiQL(title="My Flask GraphQL")


@app.route("/graphql", methods=["GET"])
def graphql_playground():
    html = explorer.html(request)
    # On GET request serve GraphQL Playground
    # You don't need to provide Playground if you don't want to
    # but keep on mind this will not prohibit clients from
    # exploring your API using desktop GraphQL Playground app.
    return html, 200


@app.route("/graphql", methods=["POST"])
def graphql_server():
    # GraphQL queries are always sent as POST
    data = request.get_json()

    # Note: Passing the request to the context is optional.
    # In Flask, the current request is always accessible as flask.request
    success, result = graphql_sync(
        schema,
        data,
        context_value={"request": request},
        root_value={"hello": "Hello Flask!"},
        debug=app.debug,
    )

    status_code = 200 if success else 400
    return jsonify(result), status_code


client = app.test_client()


def test_execute_graphql_query_on_post_request():
    response = client.post("/graphql", json={"query": "{ hello }"})
    assert response.status_code == HTTPStatus.OK
    assert response.json == {
        "data": {
            "hello": "Hello Flask!",
        },
    }


def test_execution_error_nulling_data_returns_200_status_code():
    response = client.post("/graphql", json={"query": "{ notNull }"})
    assert response.status_code == HTTPStatus.OK
    assert response.json["data"] is None
    assert response.json["errors"][0]["path"] == ["notNull"]


def test_variable_coercion_error_returns_400_status_code():
    response = client.post(
        "/graphql",
        json={
            "query": "query Echo($text: String!) { echo(text: $text) }",
            "variables": {"text": 1},
        },
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json["errors"]


def test_validation_error_returns_400_status_code():
    response = client.post("/graphql", json={"query": "{ unknownField }"})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert "data" not in response.json
    assert response.json["errors"]


def test_return_api_explorer_on_get_request():
    response = client.get("/graphql")
    assert response.status_code == HTTPStatus.OK
    assert b"graphiql" in response.data
