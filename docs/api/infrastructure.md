<a id="infrastructure"></a>

# Infrastructure

Infrastructure adapters: configuration loading, file discovery, docstring extraction, file I/O, and plugin loading.

<a id="module-glossa.infrastructure.config"></a>

<a id="configuration"></a>

## Configuration

Resolve the root of a project and load the glossa configuration file.

The root is resolved in this order: the option `--root`, the environment
variable `GLOSSA_ROOT`, the nearest ancestor of the current folder that holds
a configuration file, and the current folder. The configuration file is
`config/tools/glossa.yml` or `glossa.yml` below the root, or the same names
with the extension `.toml`.

<a id="glossa.infrastructure.config.ROOT_VARIABLE"></a>

### glossa.infrastructure.config.ROOT_VARIABLE *= 'GLOSSA_ROOT'*

Environment variable naming the root when `--root` is absent.

<a id="glossa.infrastructure.config.SETTINGS_NAMES"></a>

### glossa.infrastructure.config.SETTINGS_NAMES *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), ...]* *= ('glossa.yml', 'glossa.toml')*

Names of the configuration file, one in YAML and one in TOML.

<a id="glossa.infrastructure.config.SETTINGS_FOLDER"></a>

### glossa.infrastructure.config.SETTINGS_FOLDER *= PosixPath('config/tools')*

Folder below the root that may hold the configuration file.

<a id="glossa.infrastructure.config.settings_candidates"></a>

### glossa.infrastructure.config.settings_candidates(folder)

Return the configuration files that exist below *folder*.

* **Parameters:**
  **folder** (*Path*) – Folder searched in `config/tools/` and at its own level.
* **Returns:**
  Existing configuration files, those of `config/tools/` first.
* **Return type:**
  [list](https://docs.python.org/3/builtins/stdtypes.html#list)[Path]

<a id="glossa.infrastructure.config.resolve_root"></a>

### glossa.infrastructure.config.resolve_root(option, environ, cwd)

Return the root of the project, resolved in the order of the conventions.

* **Parameters:**
  * **option** (*Path* *|* *None*) – Value of `--root`, relative to *cwd* when it is not absolute.
  * **environ** (*Mapping* *[*[*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *,* [*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *]*) – Environment, read for `GLOSSA_ROOT`.
  * **cwd** (*Path*) – Current folder.
* **Returns:**
  Absolute path of the root: the option, then the environment variable,
  then the nearest ancestor of *cwd* holding a configuration file, then *cwd*.
* **Return type:**
  Path
* **Raises:**
  [**ConfigurationError**](errors.md#glossa.errors.ConfigurationError) – If the folder named by the option or by the variable does not exist.

<a id="glossa.infrastructure.config.ConfigLoader"></a>

### *class* glossa.infrastructure.config.ConfigLoader(base_path)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Load the glossa configuration file of a root.

<a id="glossa.infrastructure.config.ConfigLoader.load"></a>

#### load(config_path=None)

Return raw configuration dictionary.

* **Parameters:**
  **config_path** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str) *|* *None* *,* *optional*) – Explicit path to a configuration file, relative to the current folder.
  When `None`, read `config/tools/glossa.<ext>` or
  `glossa.<ext>` below the root, where `<ext>` is `yml` or
  `toml`.
* **Returns:**
  Raw, unvalidated configuration data. An empty dict is returned
  when no configuration file exists below the root.
* **Return type:**
  [dict](https://docs.python.org/3/builtins/stdtypes.html#dict)[[str](https://docs.python.org/3/builtins/stdtypes.html#str), [object](https://docs.python.org/3/builtins/functions.html#object)]
* **Raises:**
  [**ConfigurationError**](errors.md#glossa.errors.ConfigurationError) – If the explicit file does not exist, if several configuration files
      exist below the root, or if the file cannot be read or parsed.

<a id="module-glossa.infrastructure.discovery"></a>

<a id="discovery"></a>

## Discovery

Discovery of the Python source files under a set of paths.

<a id="glossa.infrastructure.discovery.FileDiscovery"></a>

### *class* glossa.infrastructure.discovery.FileDiscovery(base_path)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Walk configured paths and yield Python source files.

<a id="glossa.infrastructure.discovery.FileDiscovery.discover"></a>

#### discover(paths, exclude=())

Yield source-id strings for Python source files.

<a id="module-glossa.infrastructure.extraction"></a>

<a id="extraction"></a>

## Extraction

Extraction of the documentable symbols of a source file from its syntax tree.

<a id="glossa.infrastructure.extraction.ASTExtractor"></a>

### *class* glossa.infrastructure.extraction.ASTExtractor

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Extract lintable targets from Python source text using the AST.

<a id="glossa.infrastructure.extraction.ASTExtractor.extract"></a>

#### extract(source_id, source_text)

Parse *source_text* and return all extracted targets.

* **Parameters:**
  * **source_id** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Project-relative POSIX path used to build `SourceRef` values.
  * **source_text** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Full text content of the Python source file.
* **Returns:**
  One `ExtractedTarget` per documentable symbol in the file.
* **Return type:**
  [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[ExtractedTarget](domain-contracts.md#glossa.domain.contracts.extraction.ExtractedTarget), …]
* **Raises:**
  [**ExtractionError**](errors.md#glossa.errors.ExtractionError) – If the source text cannot be parsed as valid Python.

<a id="module-glossa.infrastructure.files"></a>

<a id="files"></a>

## Files

Access to the source files on the local disk.

<a id="glossa.infrastructure.files.LocalFilePort"></a>

### *class* glossa.infrastructure.files.LocalFilePort(base_path)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Read source files and write edited output.

<a id="glossa.infrastructure.files.LocalFilePort.read"></a>

#### read(source_id)

Return the text of a source file, decoded as UTF-8.

* **Parameters:**
  **source_id** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Path of the file, absolute or relative to the base folder.
* **Returns:**
  Text of the file.
* **Return type:**
  [str](https://docs.python.org/3/builtins/stdtypes.html#str)

<a id="glossa.infrastructure.files.LocalFilePort.write"></a>

#### write(source_id, content)

Replace the text of a source file, encoded as UTF-8.

* **Parameters:**
  * **source_id** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Path of the file, absolute or relative to the base folder.
  * **content** ([*str*](https://docs.python.org/3/builtins/stdtypes.html#str)) – Text to write.
* **Raises:**
  [**FileWriteError**](errors.md#glossa.errors.FileWriteError) – If the system refuses the writing.

<a id="module-glossa.infrastructure.plugins"></a>

<a id="plugins"></a>

## Plugins

Loading of the rules that other packages provide.

<a id="glossa.infrastructure.plugins.EntryPointPluginLoader"></a>

### *class* glossa.infrastructure.plugins.EntryPointPluginLoader

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

Load third-party rule providers from entry points.

<a id="glossa.infrastructure.plugins.EntryPointPluginLoader.load_plugins"></a>

#### load_plugins()

Instantiate the provider that each entry point of the group `glossa.rules` names.

* **Returns:**
  One provider per entry point, empty when no plugin is installed.
* **Return type:**
  [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[RuleProvider](application.md#glossa.application.protocols.RuleProvider), …]
* **Raises:**
  [**PluginLoadError**](errors.md#glossa.errors.PluginLoadError) – If a provider cannot be imported or instantiated.
