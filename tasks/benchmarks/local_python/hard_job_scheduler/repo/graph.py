def dependency_finish_time(job, starts, jobs_by_id):
    finish = 0
    for dep_id in job.get("deps", []):
        dep = jobs_by_id[dep_id]
        finish = max(finish, starts[dep_id] + dep["duration"])
    return finish
