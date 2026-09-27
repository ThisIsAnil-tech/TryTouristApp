import {api} from "./client";
export const getExperiments=()=>api("/experiments/admin/catalog");