# MIT License
#
# Copyright (c) 2024-2026 David C Ellis
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""
Python 3.14 has new annotations methods, but does not provide any correct way to handle VALUE
annotation generation for new __init__ methods.

The approach taken here is to try to use VALUE annotations, if those fail it falls back to
STRING annotations, as if __future__ annotations actually arrived.

Hopefully in a future version of Python we will have complete, correct, performant annotations
so we can use a more standard format.
"""

__lazy_modules__ = ["annotationlib", "reannotate"]

import sys

# fmt: off
if sys.version_info >= (3, 15):  # cover-req-ge3.15
    import annotationlib as _annotationlib
    import reannotate as _reannotate
else:  # cover-req-lt3.15
    class _LazyAnnotationLib:
        def __getattr__(self, item):
            global _annotationlib
            import annotationlib  # type: ignore
            _annotationlib = annotationlib
            return getattr(annotationlib, item)

    class _LazyReannotate:
        def __getattr__(self, item):
            global _reannotate
            import reannotate
            _reannotate = reannotate
            return getattr(reannotate, item)

    _annotationlib = _LazyAnnotationLib()
    _reannotate = _LazyReannotate()
# fmt: on


def _get_annotate_from_class_namespace(ns):
    # Copied from annotationlib.py to try to save an import
    try:
        return ns["__annotate__"]
    except KeyError:
        return ns.get("__annotate_func__", None)


def get_func_annotations(func):
    """
    Given a function, return the annotations dictionary

    :param func: function object
    :return: dictionary of annotations
    """
    # Try to get `__annotations__` for VALUE annotations first
    try:
        raw_annotations = func.__annotations__
    except Exception:
        annotations = _reannotate.get_deferred_annotations(func)
    else:
        annotations = raw_annotations.copy()

    return annotations


def get_ns_annotations(ns, cls=None):
    """
    Given a class namespace, attempt to retrieve the
    annotations dictionary.

    :param ns: Class namespace (eg cls.__dict__)
    :param cls: Class if available
    :return: dictionary of annotations
    """

    annotations = ns.get("__annotations__")
    if annotations is not None:
        annotations = annotations.copy()
    else:
        # See if we're using PEP-649 annotations
        annotate = _get_annotate_from_class_namespace(ns)
        if annotate:
            try:
                annotations = annotate(1)  # Format.VALUE is 1
            except Exception:
                annotations = _reannotate.call_annotate_deferred(annotate, owner=cls)
        else:
            # See if `__annotations_cache__` exists
            # This happens if a user sets `__annotations__` on a class
            annotations = ns.get("__annotations_cache__")

    if annotations is None:
        annotations = {}

    return annotations


def resolve_type(obj, stringify_forwardrefs=False):
    """
    Resolve a DeferredAnnotation or return the original object

    :param obj: object or deferred annotation
    :param stringify_forwardrefs: return a string instead of a forwardref if
                                  evaluation fails, defaults to False
    :return: Evaluated reference
    """
    # fmt: off
    if (
        "reannotate" in sys.modules
        and isinstance(obj, (_reannotate.DeferredAnnotation, _annotationlib.ForwardRef))
    ):
        if stringify_forwardrefs:
            try:
                return obj.evaluate(format=_annotationlib.Format.VALUE)
            except Exception:
                return obj.evaluate(format=_annotationlib.Format.STRING)
        else:
            return obj.evaluate(format=_annotationlib.Format.FORWARDREF)
    # fmt: on

    return obj


def apply_annotations(obj, annotations):
    """
    Apply annotations to an object

    If ``reannotate`` has been imported, a new __annotate__ function will
    be created to handle deferred annotations. Otherwise the annotations
    will be attached to `__annotations__` as there are no forward references.

    :param obj: object to annotate
    :param annotations: annotations dictionary
    """
    if "reannotate" in sys.modules:
        obj.__annotate__ = _reannotate.ReAnnotate(annotations)
    else:
        obj.__annotations__ = annotations


def is_classvar(hint):
    if isinstance(hint, str):
        # String annotations, just check if the string 'ClassVar' is in there
        # This is overly broad and could be smarter.
        return "ClassVar" in hint
    else:
        _typing = sys.modules.get("typing")
        has_reannotate = "reannotate" in sys.modules
        if _typing:
            _Annotated = _typing.Annotated
            _get_origin = _typing.get_origin

            if _get_origin(hint) is _Annotated:
                # Extract from `Annotated` in a resolved annotation
                hint = getattr(hint, "__origin__", None)

            elif has_reannotate and isinstance(hint, _reannotate.DeferredAnnotation):
                # Extract from a deferred annotation
                # Include unwrapping from annotated if necessary
                origin, args = _reannotate.get_origin(hint), _reannotate.get_args(hint)
                if origin is None:
                    # Could be a plain classvar with no subscript
                    hint = hint.evaluate(format=_annotationlib.Format.FORWARDREF)
                else:
                    origin = origin.evaluate(format=_annotationlib.Format.FORWARDREF)
                    if origin is _Annotated:
                        if args:
                            # Try to get the origin again
                            origin = _reannotate.get_origin(args[0])
                            if origin is None:
                                # Potentially a plain `ClassVar` with no subscript
                                hint = args[0].evaluate(format=_annotationlib.Format.FORWARDREF)
                            else:
                                # Potentially a ClassVar with a subscript
                                # We're not going to recurse any further so try to evaluate
                                hint = origin.evaluate(format=_annotationlib.Format.FORWARDREF)
                        else:
                            # No argument Annotated?
                            # This is invalid, but also not a ClassVar
                            return False
                    else:
                        hint = origin
            if (
                hint is _typing.ClassVar
                or getattr(hint, "__origin__", None) is _typing.ClassVar
            ):
                return True
    return False
