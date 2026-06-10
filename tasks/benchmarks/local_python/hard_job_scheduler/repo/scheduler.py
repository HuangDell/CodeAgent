from graph import dependency_finish_time


def schedule_jobs(jobs):
    jobs_by_id = {job["id"]: job for job in jobs}
    starts = {}
    remaining = list(jobs)

    while remaining:
        progressed = False
        for job in list(remaining):
            if all(dep in starts for dep in job.get("deps", [])):
                starts[job["id"]] = dependency_finish_time(job, starts, jobs_by_id)
                remaining.remove(job)
                progressed = True
        if not progressed:
            raise ValueError("dependency cycle")

    return starts
