# HolyC++

HolyC++ is a project aimed at providing a seamless integration of C features with a more modern and user-friendly syntax. It includes a tokenizer and various utilities to facilitate the translation and handling of C code.

## Features
- Tokenization of C code
- Direct translation of common C functions and types
- Handling of modern C syntax
- Utilities for memory management and file operations
- Support for time and date functions
- Error handling and assertions


## Installation

To install HolyC++, clone the repository and set up the environment:

```bash
git clone https://github.com/yourusername/HolyCpp.git
cd HolyCpp
make build
make install
```

The built `hcpp` executable includes its JSON configuration and can be run
from any working directory. Translation requires `gcc` to be installed.

## Usage

After installation, you can use HolyC++ to tokenize and process HolyC++ code. Here is an example of how to use it:

```bash
holycpp translate input.hcpp
```

Replace `input.hcpp` with your source HolyC++ file.

Source files can import other `.hcpp` files with a top-level directive:

```c
import "lib/helpers.hcpp";
```

Import paths are resolved relative to the file containing the directive. Each
file is processed once per translation, so repeated and cyclic imports do not
duplicate source content.

For more advanced usage and options, refer to the documentation or run:

```bash
holycpp --help
```

### This repository is a fork of [HolyC For Linux](https://github.com/jamesalbert/HolyC-for-Linux)