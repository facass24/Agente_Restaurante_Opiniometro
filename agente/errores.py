"""Errores propios del agente. El agente atrapa estos tipos y nunca errores crudos."""


class ErrorAgente(Exception):
    """Base de los errores controlados del agente."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


class ErrorValidacion(ErrorAgente):
    """La entrada del usuario no es válida."""


class ErrorLimite(ErrorAgente):
    """Se alcanzó un tope (reseñas, llamadas al modelo, herramientas...)."""


class ErrorHerramienta(ErrorAgente):
    """Una herramienta no existe o falló al ejecutarse."""


class ErrorBorradorNoEncontrado(ErrorAgente):
    """El borrador no existe."""


class ErrorBorradorYaDecidido(ErrorAgente):
    """El borrador ya fue aprobado, editado o rechazado: la decisión es definitiva."""


class ErrorConfirmacionRequerida(ErrorAgente):
    """Falta la confirmación extra para un borrador urgente o con observaciones."""