def espera_dinamica(pagina, segundos_totales, mensaje_base):
    """
    Realiza una pausa visual en la terminal con un contador descendente en la misma línea.
    """
    segundos_enteros = int(segundos_totales)
    milisegundos_restantes = int((segundos_totales - segundos_enteros) * 1000)

    for restante in range(segundos_enteros, 0, -1):
        # \r mueve el cursor al inicio. end="" evita el salto de línea. flush=True fuerza el renderizado.
        print(f"\r{mensaje_base} -> Quedan {restante}s...   ", end="", flush=True)
        pagina.wait_for_timeout(1000)

    # Esperamos los milisegundos sobrantes si la pausa tenía decimales (ej. 4.5 segundos)
    if milisegundos_restantes > 0:
        pagina.wait_for_timeout(milisegundos_restantes)

    # Limpiamos la línea al terminar y damos un salto de línea final para el siguiente Log
    print(f"\r{mensaje_base} -> ¡Completado!" + " " * 20)
