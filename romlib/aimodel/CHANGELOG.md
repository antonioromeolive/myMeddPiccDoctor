# romlib.aimodel changelog

SemVer: MAJOR = a name of `__all__` removed or changed incompatibly, or a models file that older versions read
differently (`MODELS_FORMAT`); MINOR = something added; PATCH = a fix with the same interface. The interface is
`API.txt`.

## 1.1.0 (2026-12-21)
- `set_hosted_tools_check(check)`: a function asked at every request; False = no request asks for a tool run by the
  provider (`tools = websearch`, the `api.` parameters `tools`, `tool_choice`, `web_search_options`, `mcp_servers`,
  `plugins`).
- `AIModelFactory.check_provider_again(provider)`: the models of an Ollama provider discovered again when its server
  answers now; `AIModelFactory.is_ollama_provider(provider)`; `AIModelOllama.server_answers()`, `forget_servers()`.
- `AIModel.is_local()`: what is sent to the model stays on this machine or its private network (an Ollama model with its
  weights on a server with a private address, the fake models; False for every other provider, a cloud model, a copy of
  one under another name, a fallback server elsewhere). `AIModelFactory.is_model_local(model, provider)`,
  `local_models()`; `AIModelOllama.is_private_server()`, `remember_cloud_copies()`.

## 1.0.0 (2026-12-12)
- First versioned release, taken out of myLocalChat: the model base class (was `AIModel.py`), the providers (were
  `AIModelAzure.py`, `AIModelClaude.py`, `AIModelOllama.py`, `AIModelOllamaGeneric.py`, `AIModelFake.py`,
  `openai_answers_decoder.py`, `ollama_utils.py`), the factory (was `AIModelFactory.py`), the models files: read (was
  `AIModelIni.py`), written (the models part of `AIModelFiles.py`), brought up to date (was `AIModelUpdate.py`,
  `update_home_models()` is now `update_models_directory()`). The classes and functions are imported at their first
  use (the SDKs take about 1 s), the constants and `configure()` with the package.
- `configure()`: the models folder, the folder of the files `add_provider()` starts from (default: the catalog), the
  parameter store of the retries and of the Ollama timeout, the fallback model of each provider, the hook called for a
  discovered Ollama model.
- The catalog of models files (`models/`, `CATALOG_DIRECTORY`) travels with the package (was `DAT/models`).
- Every variable a model reads is a `$NAME` of its models file: the code no longer reads `OLLAMA_API_BASE`,
  `OLLAMA_API_KEY` nor `OLLAMA_FALLBACK_API_BASE` by itself. An Ollama provider without `endpoint` uses
  `http://localhost:11434`, without `api_key` sends no key, without `fallback_endpoint` has no fallback server.
  `new_provider_defaults()` keeps the `api_key` of the shipped Ollama file (`$OLLAMA_API_KEY`).
- The default model of a program is the program's: `AIModelFactory.available_model(provider, preferred)` gives the
  configured model used in place of one that is not (was `get_default_provider_and_model()`, which read the
  properties file).
