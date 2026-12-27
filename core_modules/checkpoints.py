import shutil

RESERVE = 512 * 1024**2


def budget(folder):
    with (folder/"mesh.su2").open("rb") as mesh:
        nodes = next((int(line.split(b"=")[1].split()[0]) for line in mesh
                      if line.partition(b"=")[0].strip().upper() == b"NPOIN"), 0)
    if nodes <= 0:
        raise ValueError("缺少有效网格点数 / Invalid mesh point count")
    required = RESERVE + nodes * 1600
    free = shutil.disk_usage(folder).free
    print(f"磁盘预检 / Disk estimate {required/2**20:.0f} MiB incl. reserve · free {free/2**20:.0f} MiB")
    if free < required:
        raise OSError(28, "空间不足 / Not enough space for solver output", str(folder))
    return required
