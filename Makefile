.PHONY: test report

test:
	python -m unittest discover -s tests -v

report:
	python -m loadprobe --url http://127.0.0.1:8480/healthz --workers 4 --duration 10 \
		--format html --out report.html
