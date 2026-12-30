'''Convert validated collaboration metrics JSON into XML.'''

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

from tools import validate_metrics

FIELDS = ('members', 'sessions', 'messages', 'peerMessages', 'pending')


def metrics_xml(text: str) -> str:
    '''Return newline-free XML for validated metrics JSON.'''
    if not validate_metrics.validate(text):
        raise ValueError('Invalid metrics JSON')

    data = json.loads(text)

    root = ET.Element('metrics')
    for field in FIELDS:
        ET.SubElement(root, field).text = str(data[field])

    return ET.tostring(root, encoding='unicode')
