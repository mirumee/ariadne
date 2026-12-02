# CHANGELOG

All notable unreleased changes to this project will be documented in this file.

For released versions, see the [Releases](https://github.com/mirumee/ariadne/releases) page.

## Unreleased

### Security

- Limit the number of subscriptions active at the same time on a single websocket connection in `GraphQLTransportWSHandler` and `GraphQLWSHandler`. The default limit is `100` and can be changed with the new `max_subscriptions_per_connection` option (`None` disables it). Subscriptions over the limit are rejected with an `error` message for that operation.
- `GraphQLWSHandler`: starting an operation with an ID that is already in use now stops the previous operation instead of leaving it running with no way to stop it.
- `GraphQLWSHandler`: stopping a subscription that is waiting for its next result no longer fails with `RuntimeError: aclose(): asynchronous generator is already running`. Active subscriptions are now closed correctly when the client stops them or disconnects.

### Changed

- `GraphQLWSHandler`: subscriptions that complete on their own are removed from the connection's active operations, and `on_complete` is called for them right away instead of when the client disconnects.
- `Operation` dataclass has a new optional `task` field with the `asyncio.Task` sending the operation's results.

### Fixed

- Close `graphql-transport-ws` connection with `4403: Forbidden` code and the error message as the reason when `on_connect` raises `WebSocketConnectionError`. Starlette 0.18 or later is now required, because earlier versions can't send a close reason


