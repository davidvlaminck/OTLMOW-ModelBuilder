import re
from pathlib import Path

import pytest

from otlmow_modelbuilder.OTLExtraChecker import OTLExtraChecker


def _naam_object_lines():
    return [
        '# coding=utf-8',
        'from otlmow_model.OtlmowModel.BaseClasses.OTLObject import OTLAttribuut',
        'from ..BaseClasses.StringField import StringField',
        '',
        '',
        'class AIMNaamObject(AIMObject):',
        '    """AIM Naam Object."""',
        '',
        "    typeURI = 'https://wegenenverkeer.data.vlaanderen.be/ns/abstracten#AIMNaamObject'",
        '',
        '    def __init__(self):',
        '        super().__init__()',
        '',
        "        self._naam = OTLAttribuut(field=StringField,",
        "                                  naam='naam',",
        "                                  label='Naam',",
        "                                  objectUri='https://wegenenverkeer.data.vlaanderen.be/ns/abstracten#AIMNaamObject.naam',",
        "                                  definition='De naam van het object.',",
        '                                  owner=self)',
        '',
    ]


def _naampad_object_lines():
    return [
        '# coding=utf-8',
        'from ...Classes.ImplementatieElement.AIMNaamObject import AIMNaamObject',
        'from ..BaseClasses.StringField import StringField',
        '',
        '',
        'class NaampadObject(AIMNaamObject):',
        '    """Naampad Object."""',
        '',
        "    typeURI = 'https://wegenenverkeer.data.vlaanderen.be/ns/abstracten#NaampadObject'",
        '',
        '    def __init__(self):',
        '        super().__init__()',
        '',
        "        self._naampad = OTLAttribuut(field=StringField,",
        "                                     naam='naampad',",
        "                                     label='Naampad',",
        "                                     objectUri='https://wegenenverkeer.data.vlaanderen.be/ns/abstracten#NaampadObject.naampad',",
        "                                     definition='De naampad van het object.',",
        '                                     owner=self)',
        '',
    ]


def _write_naam_object(tmp_path: Path):
    target = tmp_path / 'Classes' / 'ImplementatieElement' / 'AIMNaamObject.py'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('\n'.join(_naam_object_lines()))
    return target


def _write_naampad_object(tmp_path: Path):
    target = tmp_path / 'Classes' / 'ImplementatieElement' / 'NaampadObject.py'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('\n'.join(_naampad_object_lines()))
    return target


def test_modify_naamfield_adds_import_and_replaces_field(tmp_path):
    path = _write_naam_object(tmp_path)

    OTLExtraChecker.modify_naamfield(tmp_path)

    content = path.read_text()
    assert 'import re\n' in content
    assert 'class NaamField(StringField):\n' in content
    assert "self._naam = OTLAttribuut(field=NaamField,\n" in content
    assert 'field=StringField' not in content


def test_modify_naamfield_missing_file_is_noop(tmp_path):
    OTLExtraChecker.modify_naamfield(tmp_path)

    assert not (tmp_path / 'Classes' / 'ImplementatieElement' / 'AIMNaamObject.py').exists()


def test_modify_naampad_field_adds_import_and_replaces_field(tmp_path):
    path = _write_naampad_object(tmp_path)

    OTLExtraChecker.modify_naampad_field(tmp_path)

    content = path.read_text()
    assert 'import re\n' in content
    assert 'class NaampadField(NaamField):\n' in content
    assert "self._naampad = OTLAttribuut(field=NaampadField,\n" in content
    assert 'from ...Classes.ImplementatieElement.AIMNaamObject import AIMNaamObject, NaamField\n' in content
    assert 'field=StringField' not in content


def test_modify_naampad_field_missing_file_is_noop(tmp_path):
    OTLExtraChecker.modify_naampad_field(tmp_path)

    assert not (tmp_path / 'Classes' / 'ImplementatieElement' / 'NaampadObject.py').exists()


def test_modify_for_extra_checks_calls_both(tmp_path):
    _write_naam_object(tmp_path)
    _write_naampad_object(tmp_path)

    OTLExtraChecker.modify_for_extra_checks(tmp_path)

    naam_content = (tmp_path / 'Classes' / 'ImplementatieElement' / 'AIMNaamObject.py').read_text()
    naampad_content = (tmp_path / 'Classes' / 'ImplementatieElement' / 'NaampadObject.py').read_text()

    assert 'class NaamField(StringField):\n' in naam_content
    assert 'class NaampadField(NaamField):\n' in naampad_content


def _load_generated_class(content: str, split_marker: str, class_name: str, namespace: dict):
    source = '\n'.join(
        line for line in content.split(split_marker)[0].splitlines()
        if not line.startswith('from ')
    )
    exec(source, namespace)
    return namespace[class_name]


def test_modify_naamfield_custom_regex_validates_as_expected(tmp_path):
    path = _write_naam_object(tmp_path)
    custom_regex = r'^[a-z0-9_.\-]+$'

    OTLExtraChecker.modify_naamfield(tmp_path, naam_regex=custom_regex)

    namespace = {'re': re, 'StringField': type('StringField', (), {'validate': classmethod(lambda cls, v, a: True)})}
    naam_cls = _load_generated_class(path.read_text(), 'class AIMNaamObject', 'NaamField', namespace)
    attr = type('Attr', (), {'owner': object()})()
    assert naam_cls.validate('my_object-1.a', attr) is True
    assert naam_cls.validate('BAD UPPER', attr) is False


def test_modify_naampad_field_custom_regex_validates_as_expected(tmp_path):
    path = _write_naampad_object(tmp_path)
    custom_regex = r'^[a-z_]+(?:/[a-z_]+)*$'

    OTLExtraChecker.modify_naampad_field(tmp_path, naampad_regex=custom_regex)

    namespace = {'re': re, 'NaamField': type('NaamField', (), {})}
    naampad_cls = _load_generated_class(path.read_text(), 'class NaampadObject', 'NaampadField', namespace)
    attr = type('Attr', (), {'owner': type('Owner', (), {'naam': None})()})()
    assert naampad_cls.validate('part_one/part_two', attr) is True
    assert naampad_cls.validate('PartOne/123', attr) is False


def test_modify_for_extra_checks_forwards_custom_regexes(tmp_path):
    _write_naam_object(tmp_path)
    _write_naampad_object(tmp_path)
    naam_regex = r'^[a-z_]+$'
    naampad_regex = r'^[a-z_]+/[a-z_]+$'

    OTLExtraChecker.modify_for_extra_checks(
        tmp_path,
        naam_regex=naam_regex,
        naampad_regex=naampad_regex,
    )

    naam_content = (tmp_path / 'Classes' / 'ImplementatieElement' / 'AIMNaamObject.py').read_text()
    naampad_content = (tmp_path / 'Classes' / 'ImplementatieElement' / 'NaampadObject.py').read_text()

    assert repr(naam_regex) in naam_content
    assert repr(naampad_regex) in naampad_content


def test_modify_naamfield_invalid_regex_raises_without_modifying_file(tmp_path):
    path = _write_naam_object(tmp_path)
    original = path.read_text()

    with pytest.raises(re.error):
        OTLExtraChecker.modify_naamfield(tmp_path, naam_regex='[unclosed')

    assert path.read_text() == original


def test_modify_naampad_field_invalid_regex_raises_without_modifying_file(tmp_path):
    path = _write_naampad_object(tmp_path)
    original = path.read_text()

    with pytest.raises(re.error):
        OTLExtraChecker.modify_naampad_field(tmp_path, naampad_regex='[unclosed')

    assert path.read_text() == original


def test_modify_naamfield_escapes_quotes_in_custom_regex(tmp_path):
    path = _write_naam_object(tmp_path)
    custom_regex = r"^[a-z'_\-]+$"

    OTLExtraChecker.modify_naamfield(tmp_path, naam_regex=custom_regex)

    namespace = {'re': re, 'StringField': type('StringField', (), {'validate': classmethod(lambda cls, v, a: True)})}
    naam_cls = _load_generated_class(path.read_text(), 'class AIMNaamObject', 'NaamField', namespace)
    attr = type('Attr', (), {'owner': object()})()
    assert naam_cls.validate("o'brien_a", attr) is True
    assert naam_cls.validate('BAD', attr) is False
