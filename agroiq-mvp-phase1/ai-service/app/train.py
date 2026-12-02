"""Fine-tune official YOLO11n on a trusted, manually downloaded detection dataset."""
import argparse
import os
import shutil
from pathlib import Path
import yaml
from ultralytics import YOLO, settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--epochs', type=int, default=25)
    parser.add_argument('--batch', type=int, default=8)
    args = parser.parse_args()
    root = Path('/app/datasets/avocado')
    original = root / 'data.yaml'
    if not original.is_file():
        raise SystemExit('Falta datasets/avocado/data.yaml. Extrae el ZIP YOLO de Roboflow.')
    cfg = yaml.safe_load(original.read_text(encoding='utf-8'))
    cfg['path'] = str(root)
    for split, directory in [('train','train'),('val','valid'),('test','test')]:
        if (root / directory / 'images').is_dir():
            cfg[split] = f'{directory}/images'
        elif split == 'test':
            cfg.pop(split, None)
        else:
            raise SystemExit(f'Falta {directory}/images. Revisa la estructura del ZIP.')
        if split in cfg and not (root / directory / 'labels').is_dir():
            raise SystemExit(f'Falta {directory}/labels.')
    config = root / 'data.local.yaml'
    config.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding='utf-8')
    settings.update({'sync': False})
    os.chdir('/app/models')
    model = YOLO('yolo11n.pt')
    device = 0 if os.getenv('AI_DEVICE') == 'cuda' else 'cpu'
    model.train(data=str(config), epochs=args.epochs, batch=args.batch, imgsz=640,
                device=device, workers=2, project='/app/runs', name='avocado',
                exist_ok=False, plots=True, seed=42)
    best = Path(model.trainer.best)
    if not best.is_file():
        raise SystemExit('No se generó best.pt')
    out = Path('/app/models/avocado.pt')
    tmp = out.with_suffix('.tmp')
    shutil.copy2(best, tmp)
    tmp.replace(out)
    print(f'Pesos locales: {out}. Reinicia ai-service. Resultados de entrenamiento: {best.parent.parent}')


if __name__ == '__main__':
    main()
