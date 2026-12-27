# Student guide

MEC 526 Renewable Energy, **Dr. Muhammad Saeed** | [saeed.aarib@gmail.com](mailto:saeed.aarib@gmail.com)

You need a Google account and a free GitHub account.

## Work in Colab

1. On the [course website](https://mec526-renewable-energy.streamlit.app) open the session and choose **Notebooks**. Click **Open in Colab**, or download the notebook and open it in Colab with **File > Upload notebook**.
2. **File > Save a copy in Drive.** Work in your copy, otherwise your answers are lost.
3. In the first cell write your country code, for example `LBN`, and run the cell. It makes the folder `MyDrive/MEC526/my_atlas` with everything you need.
4. Go through the notebook from top to bottom. Where you see `TODO`, write the missing step. The next cell tells you if it is right.

## Upload your results

1. Run the last cell of the notebook. You get a zip file, for example `upload_LBN.zip`.
2. Unzip it. You get one folder with your country code.
3. Sign in to GitHub and open the [upload page](https://github.com/saeed491/mec526-renewable-energy/upload/main/countries). If GitHub asks you to fork the repository, accept.
4. Drag the **whole folder** (`LBN`) into the page and wait until all files are listed.
5. Click **Propose changes**, then **Create pull request**.

A check runs on your files. If it is red, open it, read the message, correct the problem and upload again. After your lecturer accepts the files, your country appears on the [atlas map](https://saeed491.github.io/mec526-renewable-energy/) within a few minutes.

Upload again after each new layer. New files replace the old ones.

## Rules

- **Change only your own country folder.** The check refuses anything else.
- **Raw data stay in your Drive.** Only results go to GitHub, no file above 20 MB.
- **This page is public.** Do not write your name or student number in any file. Your GitHub user name is visible, so choose one that does not show your full name if you prefer.
- **Name every source.** The downloads write `sources.csv` for you. Add by hand anything else you use.

## If a download does not work

- Power lines, roads, pipelines and protected areas come from the course copy in `course_maps`. They load in seconds.
- Another download stops? Run the cell again. It continues where it stopped.
- Still no success? Ask for the data pack of your country, for example `data_LBN.zip`. Unzip it into `MyDrive/MEC526/my_atlas/data`, so that the files are in `data/LBN`.
