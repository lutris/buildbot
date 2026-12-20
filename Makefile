include lib/container.env

shell:
	docker exec -it -e "TERM=xterm-256color" --user $(BUILDBOT_USER) $(BUILDBOT_CONTAINER) bash

rootshell:
	docker exec -it $(BUILDBOT_CONTAINER) bash

teardown:
	docker stop $(BUILDBOT_CONTAINER)
	docker rm $(BUILDBOT_CONTAINER)

image:
	tools/docker/build-image.sh

setup:
	mkdir -p builds
	docker create --interactive --name $(BUILDBOT_CONTAINER) \
		--mount type=bind,source="$$PWD"/builds,destination=$(BUILDBOT_PUBLISH_DIR),readonly=false \
		--mount type=bind,source="$$PWD",destination=$(BUILDBOT_SRC_DIR),readonly=false \
		$(BUILDBOT_IMAGE)
	docker start $(BUILDBOT_CONTAINER)
