export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  database_dialect: string;
  markets_supported: string[];
  timestamp: string;
}
