# This module commits intentional typing related crimes, ignore any errors
# type: ignore
import typing
from typing import Annotated, ClassVar

from ducktools.classbuilder.annotations import (
    get_ns_annotations,
    is_classvar,
    is_type,
)


def test_ns_annotations():
    CV = ClassVar

    class AnnotatedClass:
        a: str
        b: "str"
        c: list[str]
        d: "list[str]"
        e: typing.ClassVar[str]
        f: "ClassVar[str]"
        g: "ClassVar[forwardref]"
        h: "Annotated[ClassVar[str], '']"
        i: "Annotated[ClassVar[forwardref], '']"
        j: "CV[str]"

    annos = get_ns_annotations(vars(AnnotatedClass))

    assert annos == {
        'a': str,
        'b': "str",
        'c': list[str],
        'd': "list[str]",
        'e': typing.ClassVar[str],
        'f': "ClassVar[str]",
        'g': "ClassVar[forwardref]",
        'h': "Annotated[ClassVar[str], '']",
        'i': "Annotated[ClassVar[forwardref], '']",
        'j': "CV[str]",
    }


def test_is_classvar():
    assert is_classvar(ClassVar)
    assert is_classvar(ClassVar[str])
    assert is_classvar(ClassVar['forwardref'])

    assert is_classvar(Annotated[ClassVar[str], ''])
    assert is_classvar(Annotated[ClassVar['forwardref'], ''])

    assert is_classvar("ClassVar")
    assert is_classvar("ClassVar[str]")
    assert is_classvar("ClassVar['forwardref']")

    assert is_classvar("Annotated[ClassVar[str], '']")
    assert is_classvar("Annotated[ClassVar['forwardref'], '']")

    assert not is_classvar(str)
    assert not is_classvar(Annotated[str, ''])


def test_is_type():
    assert is_type(list, list)
    assert is_type(list[str], list)
    assert is_type(list['ref'], list)

    assert is_type(str, str)
    assert is_type("str", str)

    assert is_type("list[str]", list)

    assert is_type(Annotated[list[str], ''], list)
    assert is_type("Annotated[list[str], '']", list)


def test_replaced_annotations():
    # It turns out if something replaces __annotations__ on a class
    # it doesn't populate __annotations__, it populates __annotations_cache__
    class Example:
        a: int

    Example.__annotations__ = {'a': str}

    assert get_ns_annotations(Example.__dict__) == {'a': str}
