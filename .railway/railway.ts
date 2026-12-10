import { defineRailway, github, postgres, preserve, project, service, volume } from "railway/iac";

export default defineRailway((ctx) => {
  const db = postgres("postgres");
  const source = github("Marianagmn/CrianzApp", { branch: "main" });
  const archivos = volume("archivos-editoriales", { sizeMB: 1024 });
  const entorno = ctx.isEnvironment("production") ? "produccion" : "staging";
  const web = service("crianzapp", {
    source,
    healthcheck: "/health/ready",
    volumeMounts: { "/var/lib/crianzapp/archivos": archivos },
    env: {
      CRIANZAPP_ENTORNO: entorno,
      CRIANZAPP_BIND_IPV6: "1",
      CRIANZAPP_DEBUG: "false",
      CRIANZAPP_ZONA_HORARIA: preserve(),
      CRIANZAPP_ARCHIVOS_DIR: "/var/lib/crianzapp/archivos",
      DATABASE_URL: preserve(),
      SECRET_KEY: preserve(),
      CRIANZAPP_HOSTS_PERMITIDOS: preserve(),
      CRIANZAPP_PROXIES_CONFIABLES: preserve(),
      CRIANZAPP_PROXIES_REDES: preserve(),
    },
  });
  const migraciones = service("migraciones", {
    source,
    start: "python -m crianzapp.operacion.migrar",
    env: {
      PYTHONPATH: "/app/src",
      CRIANZAPP_ENTORNO: entorno,
      DATABASE_URL: preserve(),
    },
  });
  return project("CrianzApp", { resources: [db, archivos, web, migraciones] });
});
