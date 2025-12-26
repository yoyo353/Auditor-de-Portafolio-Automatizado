import requests
import json
import time

def obtener_perfil():
    print("Obteniendo perfil...")
    url_repos = "https://api.github.com/{usuario_github}/repos"
    response = requests.get(url_repos)
    

    if response.status_code != 200:
        print("Error al obtener el perfil")
        
    repos = response.json()
    skills_detectadas = {
            "Lenguajes": set(),
            "Frameworks/Libs (Python)": set(),
            "Frameworks/Libs (JS/Node)": set(),
            "DevOps": set()
        }

    for repo in repos:
        nombre_repo = repo["name"]
        rama_default = repo["default_branch"]

        if repo["language"]:
            skills_detectadas["Lenguajes"].add(repo['language'])
        
        base_raw_url = f"https://raw.githubusercontent.com/{usuario_github}/{nombre_repo}/{rama_default}"

        resp_pkg = requests.get(f"{base_raw_url}/package.json")
        if resp_pkg.status_code == 200:
            try:
                data = resp_pkg.json()
                deps = data.get('dependencies', {})
                # Agregamos las claves (nombres de librerías)
                skills_detectadas["Frameworks/Libs (JS/Node)"].update(deps.keys())
            except:
                pass

        
        resp_req = requests.get(f"{base_raw_url}/requirements.txt")
        if resp_req.status_code == 200:
            lineas = resp_req.text.splitlines()
            for linea in lineas:
                
                lib = linea.split('==')[0].split('>=')[0].strip()
                if lib and not lib.startswith('#'):
                    skills_detectadas["Frameworks/Libs (Python)"].add(lib)


        resp_docker = requests.get(f"{base_raw_url}/Dockerfile")
        if resp_docker.status_code == 200:
            skills_detectadas["DevOps"].add("Docker")


        time.sleep(0.1)

    return skills_detectadas


usuario = input("Ingresa el usuario de GitHub a analizar: ")
resultado = obtener_perfil_tecnico(usuario)

print("\n --- REPORTE DE CONOCIMIENTOS DETECTADOS ---")
for categoria, skills in resultado.items():
    if skills:
        print(f"\n📂 {categoria}:")
        print(", ".join(skills))
    else:
        print(f"\n📂 {categoria}: (No se detectaron archivos de configuración)")

        
