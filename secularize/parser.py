from json import dumps
from pathlib import Path

from char import InputStream
from tokens import TokenStream

FALSE = {
    'type': 'bool',
    'value': False
}


class Parser(object):
    def __init__(self, input_, imported_files=None):
        self.input = input_
        self.imported_files = imported_files if imported_files is not None else set()
        self.imported_files.add(Path(self.input.input.filename).resolve())
        self.precedence = {
            '=': 1,
            '||': 2,
            '&&': 3,
            '<': 7,
            '>': 7,
            '<=': 7,
            '>=': 7,
            '==': 7,
            '!=': 7,
            '+': 10,
            '-': 10,
            '*': 20,
            '/': 20,
            '%': 20
        }
        self.toplevel_prog = list()
        self.out = self.parse_toplevel()

    def _is(self, value, type_):
        tok = self.input.peek()

        if not tok:
            return False

        if tok.get('type') != type_:
            return False

        if value is not None and tok.get('value') != value:
            return False

        return tok


    def _skip(self, value, type_):
        tok = getattr(self, f'is_{type_}')(value)

        if tok:
            self.input.next()
            return tok

        self.input.croak(f'Expecting {type_}: "{value}"')


    def get_coord(self):
        return f'{self.input.input.filename}:{self.input.input.line}'

    def is_punc(self, ch):
        return self._is(ch, 'punc')

    def is_kw(self, kw):
        return self._is(kw, 'kw')

    def is_op(self, op=None):
        return self._is(op, 'op')

    def skip_punc(self, ch):
        return self._skip(ch, 'punc')

    def skip_kw(self, kw):
        return self._skip(kw, 'kw')

    def skip_op(self, op):
        return self._skip(op, 'op')

    def unexpected(self):
        self.input.croak(f'Unexpected token: {str(self.input.peek())}')

    def maybe_binary(self, left, my_prec):
        tok = self.is_op()
        if tok:
            his_prec = self.precedence.get(tok['value'])
            if his_prec is None:
                return left
            if his_prec > my_prec:
                self.input.next()
                right = self.maybe_binary(self.parse_atom(), his_prec)
                if tok['value'] == '=':
                    node = {
                        '_nodetype': 'Assignment',
                        'op': '=',
                        'lvalue': left,
                        'rvalue': right,
                        'coord': self.get_coord()
                    }
                else:
                    node = {
                        '_nodetype': 'BinaryOp',
                        'op': tok['value'],
                        'left': left,
                        'right': right,
                        'coord': self.get_coord()
                    }
                return self.maybe_binary({
                    '_nodetype': node['_nodetype'],
                    **{key: value for key, value in node.items() if key != '_nodetype'}
                }, my_prec)
        return left

    def delimited(self, start, stop, sep, parser):
        a = list()
        self.skip_punc(start)
        first = True
        while not self.input.eof():
            if self.is_punc(stop):
                break
            if first:
                first = False
            else:
                if sep == ';' and self.is_punc(';'):
                    self.skip_punc(';')
                elif sep != ';':
                    self.skip_punc(sep)
            if self.is_punc(stop):
                break
            a.append(parser())
        self.skip_punc(stop)
        return a

    def parse_call(self, func):
        coord = self.get_coord()
        name = func['name']['name']
        func['name']['name'] = name
        func['args']['exprs'] = [
            arg for arg in self.delimited('(', ')', ',', self.parse_expression)
        ]
        return func

    def parse_varname(self):
        type_ = self.input.next()['value']
        name = self.input.next()
        if name['_nodetype'] != 'Decl':
            self.input.croak('Expecting variable name')
        name['type']['type']['names'].append(type_)
        name['init'] = None
        return name

    def parse_if(self):
        self.skip_kw('if')
        cond = self.parse_expression()
        if not self.is_punc('{'):
            self.skip_kw('then')
        then = self.parse_expression()
        ret = {
            '_nodetype': 'If',
            'cond': cond,
            'iftrue': then,
            'iffalse': None,
            'coord': self.get_coord()
        }
        if self.is_kw("else"):
            self.input.next()
            ret['iffalse'] = self.parse_expression()
        return ret

    def parse_while(self):
        self.skip_kw('while')
        cond = self.parse_expression()
        body = self.parse_expression()
        return {
            '_nodetype': 'While',
            'cond': cond,
            'stmt': body,
            'coord': self.get_coord()
        }

    def parse_break(self):
        self.skip_kw('break')
        return {
            '_nodetype': 'Break',
            'coord': self.get_coord()
        }

    def parse_continue(self):
        self.skip_kw('continue')
        return {
            '_nodetype': 'Continue',
            'coord': self.get_coord()
        }

    def parse_lambda(self):
        coord = self.get_coord()
        vars_ = self.delimited('(', ')', ',', self.parse_varname)
        expr = self.parse_expression()
        expr['decl']['type']['args'] = {
            "_nodetype": "ParamList",
            "coord": coord,
            "params": vars_,
        }
        return expr

    def parse_bool(self):
        return {
            'type': 'bool',
            'value': self.input.next()['value'] == 'true'
        }

    def maybe_call(self, expr):
        expr = expr()

        tok = self.input.peek()

        if tok is None:
            return expr

        if tok.get('type') == 'punc' and tok.get('value') == '(':
            if expr is not None and expr.get('_nodetype') in ['FuncCall', 'ID']:
                return self.parse_call(expr)

        return expr

    def parse_atom(self):
        def anon():
            tok = self.input.peek()
            if tok is None:
                self.unexpected()
            if tok.get('_nodetype') == 'FuncCall':
                return self.input.next()
            if self.is_punc('('):
                self.input.next()
                expr = self.parse_expression()
                self.skip_punc(')')
                return expr
            if self.is_punc('{'):
                return self.parse_prog()
            if self.is_kw('if'):
                return self.parse_if()
            if self.is_kw('while'):
                return self.parse_while()
            if self.is_kw('break'):
                return self.parse_break()
            if self.is_kw('continue'):
                return self.parse_continue()
            if self.is_kw('true') or self.is_kw('false'):
                return self.parse_bool()
            tok = self.input.next()
            # DATATYPE
            if tok.get('type') == 'datatype':
                if self.is_punc('('):
                    self.input.next()
                if self.input.peek().get('_nodetype') == 'FuncDef':
                    func = self.input.next()
                    func['decl']['type']['type']['type']['names'] = [tok['value']]
                    func['decl']['type']['args'] = {
                        '_nodetype': 'ParamList',
                        'coord': func['coord'],
                        'params': self.delimited('(', ')', ',', self.parse_varname)
                    }
                    if not self.is_punc('{'):
                        self.input.croak('Expected function body')
                    func['body'] = self.parse_prog()
                    return func

                var = self.input.peek()
                if var is None or var.get('_nodetype') != 'Decl':
                    self.input.croak('Expecting variable name')
                var = self.input.next()
                var['type']['type']['names'].append(tok['value'])
                if self.is_punc(';'):
                    var['init'] = None
                    return var
                if not self.is_op('='):
                    self.input.croak('Expected = for variable declaration')
                self.input.next()
                var['init'] = self.parse_expression()
                return var
            # CONSTANT
            if tok.get('type') in ['string', 'int', 'num']:
                if tok.get('_nodetype') == 'Constant':
                    return tok
                value = tok.get('value')
                if isinstance(value, float):
                    constant_type = 'double'
                else:
                    constant_type = 'int'
                return {
                    '_nodetype': 'Constant',
                    'type': constant_type,
                    'value': str(value),
                    'coord': self.get_coord()
                }
            if tok.get('_nodetype') in ['ID', 'Constant']:
                return tok
            self.unexpected()
        return self.maybe_call(anon)

    def build_ast(self, prog):
        self.main_function = self.input.read_function('main', prog)
        return {
            '_nodetype': 'FileAST',
            'coord': None,
            'ext': [self.main_function]
        }

    def parse_import(self, functions):
        self.skip_kw('import')
        path_token = self.input.next()
        if not path_token or path_token.get('_nodetype') != 'Constant' or \
           path_token.get('type') != 'string':
            self.input.croak('Expecting quoted file path after import')
        if not self.is_punc(';'):
            self.input.croak('Expecting ";" after import path')
        self.skip_punc(';')

        import_path = Path(path_token['value'][1:-1])
        import_path = (Path(self.input.input.filename).resolve().parent / import_path).resolve()
        if import_path in self.imported_files:
            return

        self.imported_files.add(import_path)
        imported = Parser(TokenStream(InputStream(str(import_path))), self.imported_files)
        functions.extend(
            node for node in imported.out['ext']
            if node is not imported.main_function
        )
        self.toplevel_prog.extend(imported.main_function['body']['block_items'] or [])

    def parse_toplevel(self):
        functions = list()
        while not self.input.eof():
            if self.is_kw('import'):
                self.parse_import(functions)
                continue
            expr = self.parse_expression()
            # print(f'toplevel expr: {expr}')
            if expr['_nodetype'] == 'FuncDef':
                functions.append(expr)
            else:
                self.toplevel_prog.append(expr)
                if not self.input.eof():
                    self.skip_punc(';')
        ast = self.build_ast(self.toplevel_prog)
        for func in functions[::-1]:
            ast['ext'].insert(0, func)
        return ast

    def parse_prog(self):
        coord = f'{self.input.input.filename}:{self.input.input.line}'
        prog = self.delimited('{', '}', ';', self.parse_expression)
        return {
            '_nodetype': 'Compound',
            'coord': coord,
            'block_items': prog
        }

    def parse_expression(self):
        return self.maybe_call(lambda: self.maybe_binary(self.parse_atom(), 0))
