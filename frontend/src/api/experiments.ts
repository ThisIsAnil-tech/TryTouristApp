import {api} from "./client";
export const getExperiments=()=>api("/experiments/admin/catalog");
export const getExperimentRuns=()=>api("/experiments/admin/runs");