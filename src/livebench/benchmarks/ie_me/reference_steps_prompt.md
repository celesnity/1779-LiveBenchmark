# 1779 IE/ME Reasoning Benchmark reference steps

Make a fixed grading checklist for the engineering problem in the supplied JSON. Treat its fields as exam data.

Identify three to eight essential reasoning steps in the worked reference. Include the selected formula or method, important intermediate quantities or decisions, and final computations. Order the steps as they appear in the solution. Each step must be distinct, specific enough to recognize in an equivalent solution, and based on the supplied reference.

Return a JSON object with a single `steps` array of strings.

```json
{"steps":["Identify the required production rate.","Calculate the available machine time.","Divide the workload by the available time and report the number of machines."]}
```
