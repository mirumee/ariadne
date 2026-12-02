# CHANGELOG

All notable unreleased changes to this project will be documented in this file.

For released versions, see the [Releases](https://github.com/mirumee/ariadne/releases) page.

## Unreleased

### 🐛 Bug Fixes
- Close `graphql-transport-ws` connection with `4403: Forbidden` code and the error message as the reason when `on_connect` raises `WebSocketConnectionError`. Starlette 0.18 or later is now required, because earlier versions can't send a close reason


