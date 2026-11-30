import logging.config

from app.core.config import get_settings


def setup_logging() -> None:
    """Настраивает логирование: DEBUG в dev, INFO в prod."""
    settings = get_settings()

    logging.config.dictConfig({
        'version': 1,
        'disable_existing_loggers': False,
        'formatters': {
            'default': {'format': '%(asctime)s %(levelname)-8s %(name)s %(message)s'},
        },
        'handlers': {
            'stdout': {
                'class': 'logging.StreamHandler',
                'formatter': 'default',
                'stream': 'ext://sys.stdout',
            },
        },
        'root': {
            'handlers': ['stdout'],
            'level': 'DEBUG' if settings.debug else 'INFO',
        },
        'loggers': {
            'sqlalchemy.engine': {
                'level': 'DEBUG' if settings.debug else 'WARNING',
                'handlers': [],
                'propagate': True,
            },
        },
    })
