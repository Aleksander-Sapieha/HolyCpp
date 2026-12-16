import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pycparser import c_generator


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'secularize'))

from char import InputStream
from main import from_dict
from parser import Parser
from tokens import TokenStream


class AstConversionTests(unittest.TestCase):
    def translate_source(self, source):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.hcpp'
            path.write_text(source)
            parser = Parser(TokenStream(InputStream(str(path))))
            return c_generator.CGenerator().visit(from_dict(parser.out))

    def test_function_call_and_variable_declaration(self):
        source = 'I64 x = 2;\nprint("Hello, World!");\n'
        output = self.translate_source(source)
        self.assertIn('long x = 2;', output)
        self.assertIn('printf("Hello, World!");', output)

    def test_function_definition_and_parameter(self):
        source = 'U0 test(I16 a) { print("hello"); }\n'
        output = self.translate_source(source)
        self.assertIn('void test(short a)', output)
        self.assertIn('printf("hello");', output)

    def test_imports_are_relative_nested_and_processed_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'lib').mkdir()
            main_file = root / 'main.hcpp'
            main_file.write_text(
                'import "lib/first.hcpp";\n'
                'import "lib/first.hcpp";\n'
                'first();\n'
            )
            (root / 'lib' / 'first.hcpp').write_text(
                'import "../second.hcpp";\n'
                'import "../main.hcpp";\n'
                'U0 first() { print("first"); }\n'
            )
            (root / 'second.hcpp').write_text(
                'U0 second() { print("second"); }\n'
            )

            parser = Parser(TokenStream(InputStream(str(main_file))))
            output = c_generator.CGenerator().visit(from_dict(parser.out))

            self.assertEqual(output.count('void first()'), 1)
            self.assertEqual(output.count('void second()'), 1)
            self.assertIn('first();', output)
            self.assertIn('printf("second");', output)

            subprocess.run(
                [sys.executable, str(ROOT / 'secularize' / 'main.py'), 'translate', str(main_file)],
                cwd=root, check=True, capture_output=True, text=True,
            )
            result = subprocess.run(
                [str(main_file.with_suffix(''))], check=True, capture_output=True, text=True,
            )
            self.assertEqual(result.stdout, 'first')

    def test_translate_compiles_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.hcpp'
            path.write_text('print("Hello, World!");\n')
            subprocess.run(
                [sys.executable, str(ROOT / 'secularize' / 'main.py'), 'translate', str(path)],
                cwd=directory, check=True, capture_output=True, text=True,
            )
            result = subprocess.run(
                [str(path.with_suffix(''))], check=True, capture_output=True, text=True,
            )
            self.assertEqual(result.stdout, 'Hello, World!')

    def test_while_loop_conversion(self):
        source = 'I64 i = 0;\nwhile i < 3 { i = i + 1; }\n'
        output = self.translate_source(source)
        self.assertIn('while (i < 3)', output)
        self.assertIn('i = i + 1;', output)

    def test_break_in_while_loop(self):
        source = 'while 1 { break; }\n'
        output = self.translate_source(source)
        self.assertIn('while (1)', output)
        self.assertIn('break;', output)

    def test_continue_in_while_loop(self):
        source = 'I64 i = 0;\nwhile i < 3 { i = i + 1; continue; }\n'
        output = self.translate_source(source)
        self.assertIn('while (i < 3)', output)
        self.assertIn('continue;', output)

    def test_continue_in_conditional_inside_while_loop(self):
        source = (
            'I64 i = 0;\n'
            'while i < 3 { if i == 1 then { continue; } i = i + 1; }\n'
        )
        output = self.translate_source(source)
        self.assertIn('if (i == 1)', output)
        self.assertIn('continue;', output)

    def test_translate_reports_compiler_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.hcpp'
            path.write_text('missing_function();\n')
            result = subprocess.run(
                [sys.executable, str(ROOT / 'secularize' / 'main.py'), 'translate', str(path)],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(path.with_suffix('.c').is_file())


if __name__ == '__main__':
    unittest.main()
