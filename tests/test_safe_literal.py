"""Tests for safe_literal (eval() replacement) and its use in arg_parser."""

import pytest

from bot.helper.ext_utils.bot_utils import arg_parser, safe_literal


class TestSafeLiteral:
    def test_dict(self):
        assert safe_literal('{"format": "best"}', dict) == {"format": "best"}

    def test_list(self):
        assert safe_literal("['-i', 'x']", list) == ["-i", "x"]

    def test_rejects_function_call(self):
        with pytest.raises(ValueError):
            safe_literal("__import__('os').system('id')", dict)

    def test_rejects_expression_in_dict(self):
        with pytest.raises(ValueError):
            safe_literal("{'a': open('/etc/passwd').read()}", dict)

    def test_rejects_wrong_type(self):
        with pytest.raises(ValueError):
            safe_literal("[1, 2]", dict)

    def test_rejects_non_text(self):
        with pytest.raises(ValueError):
            safe_literal({"a": 1}, dict)

    def test_rejects_too_long(self):
        with pytest.raises(ValueError):
            safe_literal("[" + "1," * 6000 + "1]", list)

    def test_rejects_deep_nesting(self):
        with pytest.raises(ValueError):
            safe_literal("[" * 5000 + "]" * 5000, list)


class TestArgParserFfmpeg:
    def _args(self):
        return {"link": "", "-ff": set()}

    def test_ff_list_literal(self):
        args = self._args()
        arg_parser(["-ff", "['-i',", "'in.mkv']"], args)
        assert ("-i", "in.mkv") in args["-ff"]

    def test_ff_code_is_not_executed(self):
        args = self._args()
        arg_parser(["-ff", "[__import__('os').system('id')]"], args)
        assert args["-ff"] == set()

    def test_ff_non_string_items_rejected(self):
        args = self._args()
        arg_parser(["-ff", "[1,", "2]"], args)
        assert args["-ff"] == set()

    def test_ff_key_name(self):
        args = self._args()
        arg_parser(["-ff", "mykey"], args)
        assert "mykey" in args["-ff"]
