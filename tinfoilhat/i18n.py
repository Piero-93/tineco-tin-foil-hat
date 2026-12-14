"""Labels shown in Home Assistant: entity names, states and options.

The code works with the English labels; they are translated only on the way to Home Assistant and back.
Entity ids and MQTT topics never change with the language, so automations keep working if you switch.
To add a language, copy the "it" block and translate the values.
"""
from __future__ import annotations

# Which list of labels each field of the state uses
FIELDS = {'status': 'status', 'mode': 'mode', 'voice_volume': 'volume', 'cleaning_method': 'method',
          'custom_water': 'water'}

LANGUAGES: dict[str, dict[str, dict[str, str]]] = {
    'en': {},
    'it': {
        'names': {
            'Tineco floor washer': 'Lavapavimenti Tineco',
            'Status': 'Stato',
            'Battery': 'Batteria',
            'Charging': 'In carica',
            'Dirty water tank full': 'Acqua sporca piena',
            'Clean water low': 'Acqua pulita bassa',
            'Self-clean progress': 'Autopulizia',
            'Mode': 'Modalità',
            'Connected': 'Collegata',
            'Voice volume': 'Volume della voce',
            'Cleaning method': 'Metodo di pulizia',
            'Max mode power': 'Max: potenza',
            'Suction mode power': 'Aspirazione: potenza',
            'Custom mode power': 'Personalizzata: potenza',
            'Custom mode water': 'Personalizzata: acqua',
            'Last cleaning': 'Ultima pulizia',
            'Last cleaning duration': "Durata dell'ultima pulizia",
            'Last self-clean': 'Ultima autopulizia',
            'Self-clean recommended': 'Autopulizia consigliata',
            'Cleanings': 'Pulizie',
            'Self-cleans': 'Autopulizie',
            'Cleaning time': 'Tempo di pulizia',
            'Session': 'Sessione',
        },
        'status': {'Off': 'Spenta', 'Docked': 'In base', 'Cleaning': 'In uso', 'Self-cleaning': 'Autopulizia',
                   'Paused': 'In pausa', 'Unknown': 'Sconosciuto'},
        'mode': {'Suction': 'Aspirazione', 'Custom': 'Personalizzata', 'Unknown': 'Sconosciuta'},
        'volume': {'Mute': 'Muto', 'Low': 'Basso', 'Medium': 'Medio', 'High': 'Alto'},
        'method': {'Clean water': 'Acqua pulita', 'Solution': 'Soluzione'},
        'water': {'Spray': 'Spruzzo', 'Wet': 'Bagnato', 'Medium': 'Medio', 'Rinse': 'Risciacquo'},
    },
}


class Translator:
    def __init__(self, language: str = 'en'):
        if language not in LANGUAGES:
            raise ValueError(f'unknown language {language!r}: available {", ".join(sorted(LANGUAGES))}')
        self.labels = LANGUAGES[language]

    def name(self, text: str) -> str:
        return self.labels.get('names', {}).get(text, text)

    def label(self, field: str, value):
        """A state value or option, for the field it belongs to (see FIELDS)."""
        table = self.labels.get(FIELDS.get(field, ''), {})
        return table.get(value, value) if isinstance(value, str) else value

    def labels_for(self, field: str, values: list[str]) -> list[str]:
        return [self.label(field, v) for v in values]

    def back(self, field: str, value: str) -> str:
        """An option chosen in Home Assistant, back to English."""
        table = self.labels.get(FIELDS.get(field, ''), {})
        return next((en for en, local in table.items() if local == value), value)

    def state(self, state: dict) -> dict:
        return {k: self.label(k, v) for k, v in state.items()}
